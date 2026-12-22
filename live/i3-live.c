/* i3-live: a GLSL scene as the moving desktop background on X11.
 *
 *   i3-live [--fps N] [--battery-fps N] SCENE.glsl GLYPHS.pgm COLOUR x16
 *   i3-live --shot W H SECONDS OUT.ppm SCENE.glsl GLYPHS.pgm COLOUR x16
 *
 * One click-through window per monitor at the bottom of the stack, so it works
 * with a compositor (picom). A monitor is redrawn only while enough of its
 * wallpaper can be seen; nothing is drawn while the screen is off.
 * Started by live-wallpaper.py. Build:
 *   cc -O2 -o i3-live i3-live.c -lX11 -lXext -lXrandr -lGL -lm
 */
#define GL_GLEXT_PROTOTYPES
#include <GL/gl.h>
#include <GL/glext.h>
#include <GL/glx.h>
#include <X11/Xatom.h>
#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <X11/extensions/Xrandr.h>
#include <X11/extensions/dpms.h>
#include <X11/extensions/shape.h>
#include <glob.h>
#include <math.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define COLOURS 16
#define MAX_MONITORS 8
#define CELL 8                    /* px, precision of the visibility check */
#define VISIBLE_AC 0.02           /* draw when at least this much is seen */
#define VISIBLE_BATTERY 0.25
#define SETTLE 3.0                /* s, keep repainting a paused picture after a change */

typedef struct {
    int x, y, w, h;
    Window win;
    GLuint fbo, tex;
    int fw, fh, scale;
    int visible, seen, drawn;     /* enough to animate; anything at all; ever drawn */
} Monitor;

static Display *dpy;
static Window root;
static XVisualInfo *visual;
static GLXContext ctx;
static Colormap cmap;
static Monitor mons[MAX_MONITORS];
static int nmons;
static GLuint prog;
static GLint u_res, u_time;
/* From the scene's first line: //! rows=N | scale=N, smooth, fps=N */
static int opt_rows, opt_scale = 1, opt_smooth, opt_fps = 20;
static volatile sig_atomic_t stop;

static void on_signal(int s) { (void)s; stop = 1; }
/* Windows may vanish between two requests; that is not an error here. */
static int ignore_error(Display *d, XErrorEvent *e) { (void)d; (void)e; return 0; }

static void die(const char *msg) { fprintf(stderr, "i3-live: %s\n", msg); exit(1); }

static double now(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec + ts.tv_nsec / 1e9;
}

static char *read_file(const char *path) {
    FILE *f = fopen(path, "rb");
    if (!f) die("cannot open the scene");
    fseek(f, 0, SEEK_END);
    long n = ftell(f);
    rewind(f);
    char *text = calloc(1, n + 1);
    if (!text || fread(text, 1, n, f) != (size_t)n) die("cannot read the scene");
    fclose(f);
    return text;
}

/* ---- OpenGL ------------------------------------------------------------ */

static const char *PRELUDE =
    "#version 330 core\n"
    "uniform vec2 R; uniform float T; uniform vec3 C[16]; uniform sampler2D G;\n"
    "out vec4 outColor;\n"
    "#define BG0H C[0]\n#define BG0 C[1]\n#define BG1 C[2]\n#define BG2 C[3]\n"
    "#define BG3 C[4]\n#define FG C[5]\n#define FG2 C[6]\n#define FG4 C[7]\n"
    "#define GRAY C[8]\n#define RED C[9]\n#define GREEN C[10]\n#define YELLOW C[11]\n"
    "#define BLUE C[12]\n#define PURPLE C[13]\n#define AQUA C[14]\n#define ORANGE C[15]\n"
    "float hash(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);"
    "return fract((q.x+q.y)*q.z);}\n"
    "float noise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);"
    "return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),"
    "mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);}\n"
    "float fbm(vec2 p){float s=0.,a=.5;for(int i=0;i<4;i++){s+=a*noise(p);p=p*2.03+17.;a*=.5;}"
    "return s;}\n"
    /* p: pixels from the top left corner */
    "vec3 scene(vec2 p);\n"
    "void main(){vec2 p=vec2(gl_FragCoord.x,R.y-gl_FragCoord.y);"
    /* a little noise hides banding in dark gradients */
    "vec3 c=scene(p);\n#ifdef SMOOTH\nc+=(hash(gl_FragCoord.xy)-.5)/255.;\n#endif\n"
    "outColor=vec4(c,1);}\n"
    "#line 1\n";

static GLuint compile(GLenum type, const char **src, int n) {
    GLuint s = glCreateShader(type);
    GLint ok;
    glShaderSource(s, n, src, NULL);
    glCompileShader(s);
    glGetShaderiv(s, GL_COMPILE_STATUS, &ok);
    if (!ok) {
        char log[4096];
        glGetShaderInfoLog(s, sizeof log, NULL, log);
        die(log);
    }
    return s;
}

static void load_glyphs(const char *path) {
    int w, h;
    FILE *f = fopen(path, "rb");
    if (!f || fscanf(f, "P5 %d %d 255", &w, &h) != 2 || w < 1 || h < 1 || w > 4096 || h > 4096)
        die("bad glyph file");
    fgetc(f);
    unsigned char *px = malloc((size_t)w * h);
    if (!px || fread(px, 1, (size_t)w * h, f) != (size_t)w * h) die("bad glyph file");
    fclose(f);
    GLuint tex;
    glGenTextures(1, &tex);
    glBindTexture(GL_TEXTURE_2D, tex);
    glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_R8, w, h, 0, GL_RED, GL_UNSIGNED_BYTE, px);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
    free(px);
}

static void load_scene(const char *path, const char *glyphs, char **colours) {
    char *text = read_file(path), head[256] = "", *p;
    sscanf(text, "//! %255[^\n]", head);
    if ((p = strstr(head, "rows="))) opt_rows = atoi(p + 5);
    if ((p = strstr(head, "scale="))) opt_scale = atoi(p + 6);
    if ((p = strstr(head, "fps="))) opt_fps = atoi(p + 4);
    if (opt_scale < 1) opt_scale = 1;
    opt_smooth = strstr(head, "smooth") != NULL;

    const char *vs = "#version 330 core\nvoid main(){vec2 p=vec2((gl_VertexID<<1)&2,"
                     "gl_VertexID&2);gl_Position=vec4(p*2.-1.,0,1);}";
    /* #version must stay first, so the define goes right after it. */
    const char *rest = strchr(PRELUDE, '\n') + 1;
    const char *fs[] = {"#version 330 core\n", opt_smooth ? "#define SMOOTH\n" : "", rest, text};
    prog = glCreateProgram();
    glAttachShader(prog, compile(GL_VERTEX_SHADER, &vs, 1));
    glAttachShader(prog, compile(GL_FRAGMENT_SHADER, fs, 4));
    glLinkProgram(prog);
    GLint ok;
    glGetProgramiv(prog, GL_LINK_STATUS, &ok);
    if (!ok) die("the scene does not link");
    free(text);

    GLuint vao;
    glGenVertexArrays(1, &vao);
    glBindVertexArray(vao);
    glUseProgram(prog);
    load_glyphs(glyphs);
    float rgb[COLOURS * 3];
    for (int i = 0; i < COLOURS; i++) {
        unsigned v = 0;
        sscanf(colours[i], "#%6x", &v);
        rgb[i * 3] = (v >> 16 & 255) / 255.f;
        rgb[i * 3 + 1] = (v >> 8 & 255) / 255.f;
        rgb[i * 3 + 2] = (v & 255) / 255.f;
    }
    glUniform3fv(glGetUniformLocation(prog, "C"), COLOURS, rgb);
    glUniform1i(glGetUniformLocation(prog, "G"), 0);
    u_res = glGetUniformLocation(prog, "R");
    u_time = glGetUniformLocation(prog, "T");
}

/* The scene is drawn into a small texture and enlarged: cheap, and for pixel
 * scenes every pixel becomes an exact square. */
static void make_target(Monitor *m) {
    m->scale = opt_rows ? (int)lround((double)m->h / opt_rows) : opt_scale;
    if (m->scale < 1) m->scale = 1;
    m->fw = (m->w + m->scale - 1) / m->scale;
    m->fh = (m->h + m->scale - 1) / m->scale;
    glGenRenderbuffers(1, &m->tex);
    glBindRenderbuffer(GL_RENDERBUFFER, m->tex);
    glRenderbufferStorage(GL_RENDERBUFFER, GL_RGB8, m->fw, m->fh);
    glGenFramebuffers(1, &m->fbo);
    glBindFramebuffer(GL_FRAMEBUFFER, m->fbo);
    glFramebufferRenderbuffer(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_RENDERBUFFER, m->tex);
    if (glCheckFramebufferStatus(GL_FRAMEBUFFER) != GL_FRAMEBUFFER_COMPLETE)
        die("no framebuffer");
}

static void render(Monitor *m, double t) {
    glBindFramebuffer(GL_FRAMEBUFFER, m->fbo);
    glViewport(0, 0, m->fw, m->fh);
    glUniform2f(u_res, m->fw, m->fh);
    glUniform1f(u_time, (float)t);
    glDrawArrays(GL_TRIANGLES, 0, 3);
}

static void draw(Monitor *m, double t) {
    glXMakeCurrent(dpy, m->win, ctx);
    render(m, t);
    glBindFramebuffer(GL_READ_FRAMEBUFFER, m->fbo);
    glBindFramebuffer(GL_DRAW_FRAMEBUFFER, 0);
    /* Anchored at the top left; what does not fit falls off right and below. */
    glBlitFramebuffer(0, 0, m->fw, m->fh, 0, m->h - m->fh * m->scale, m->fw * m->scale, m->h,
                      GL_COLOR_BUFFER_BIT, opt_smooth ? GL_LINEAR : GL_NEAREST);
    glXSwapBuffers(dpy, m->win);
    m->drawn = 1;
}

/* ---- Windows ----------------------------------------------------------- */

static Window make_window(int x, int y, int w, int h) {
    XSetWindowAttributes a = {.override_redirect = True, .colormap = cmap,
                              .background_pixmap = None, .border_pixel = 0,
                              .event_mask = ExposureMask};
    Window win = XCreateWindow(dpy, root, x, y, w, h, 0, visual->depth, InputOutput,
                               visual->visual,
                               CWOverrideRedirect | CWColormap | CWBackPixmap | CWBorderPixel |
                                   CWEventMask, &a);
    Atom type = XInternAtom(dpy, "_NET_WM_WINDOW_TYPE", False);
    Atom desktop = XInternAtom(dpy, "_NET_WM_WINDOW_TYPE_DESKTOP", False);
    XChangeProperty(dpy, win, type, XA_ATOM, 32, PropModeReplace, (unsigned char *)&desktop, 1);
    unsigned long none = 0;                  /* no shadow on the next monitor */
    XChangeProperty(dpy, win, XInternAtom(dpy, "_COMPTON_SHADOW", False), XA_CARDINAL, 32,
                    PropModeReplace, (unsigned char *)&none, 1);
    XClassHint hint = {"i3-live", "i3-live"};
    XSetClassHint(dpy, win, &hint);
    XStoreName(dpy, win, "i3-live");
    XShapeCombineRectangles(dpy, win, ShapeInput, 0, 0, NULL, 0, ShapeSet, 0);
    return win;
}

static void drop_monitors(void) {
    for (int i = 0; i < nmons; i++) {
        glDeleteFramebuffers(1, &mons[i].fbo);
        glDeleteRenderbuffers(1, &mons[i].tex);
    }
    glXMakeCurrent(dpy, None, NULL);
    for (int i = 0; i < nmons; i++) XDestroyWindow(dpy, mons[i].win);
    nmons = 0;
}

static int same_layout(XRRMonitorInfo *info, int n) {
    if (n != nmons) return 0;
    for (int i = 0; i < n; i++)
        if (info[i].x != mons[i].x || info[i].y != mons[i].y || info[i].width != mons[i].w ||
            info[i].height != mons[i].h)
            return 0;
    return 1;
}

static void find_monitors(void) {
    int n = 0;
    XRRMonitorInfo *info = XRRGetMonitors(dpy, root, True, &n);
    if (n > MAX_MONITORS) n = MAX_MONITORS;
    if (!info || n < 1 || same_layout(info, n)) {
        if (info) XRRFreeMonitors(info);
        return;
    }
    if (nmons) drop_monitors();
    for (int i = 0; i < n; i++) {
        Monitor *m = &mons[nmons++];
        *m = (Monitor){.x = info[i].x, .y = info[i].y, .w = info[i].width, .h = info[i].height};
        m->win = make_window(m->x, m->y, m->w, m->h);
        XLowerWindow(dpy, m->win);
        XMapWindow(dpy, m->win);
    }
    XRRFreeMonitors(info);
    XSync(dpy, False);
    /* Frames are timed here; waiting for vblank as well would only add delay. */
    typedef void (*SwapInterval)(Display *, GLXDrawable, int);
    SwapInterval interval =
        (SwapInterval)glXGetProcAddressARB((const GLubyte *)"glXSwapIntervalEXT");
    for (int i = 0; i < nmons; i++) {
        glXMakeCurrent(dpy, mons[i].win, ctx);
        if (interval) interval(dpy, mons[i].win, 0);
        if (prog) make_target(&mons[i]);
    }
}

/* ---- When to draw ------------------------------------------------------ */

static int is_ours(Window w) {
    for (int i = 0; i < nmons; i++)
        if (mons[i].win == w) return 1;
    return 0;
}

static void check_visible(double needed) {
    static unsigned char *grid[MAX_MONITORS];
    static int cells[MAX_MONITORS];
    Window r, parent, *kids = NULL;
    unsigned n = 0;
    if (!XQueryTree(dpy, root, &r, &parent, &kids, &n)) return;
    for (int i = 0; i < nmons; i++) {
        int size = (mons[i].w / CELL) * (mons[i].h / CELL);
        if (size > cells[i]) {
            grid[i] = realloc(grid[i], size);
            if (!grid[i]) die("out of memory");
            cells[i] = size;
        }
        memset(grid[i], 0, size);
    }
    for (unsigned k = 0; k < n; k++) {
        XWindowAttributes a;
        if (is_ours(kids[k]) || !XGetWindowAttributes(dpy, kids[k], &a)) continue;
        if (a.map_state != IsViewable || a.class != InputOutput) continue;
        for (int i = 0; i < nmons; i++) {
            Monitor *m = &mons[i];
            int gw = m->w / CELL, gh = m->h / CELL;
            int x0 = (int)ceil((a.x - m->x) / (double)CELL), y0 = (int)ceil((a.y - m->y) / (double)CELL);
            int x1 = (int)floor((a.x + a.width + 2 * a.border_width - m->x) / (double)CELL);
            int y1 = (int)floor((a.y + a.height + 2 * a.border_width - m->y) / (double)CELL);
            if (x0 < 0) x0 = 0;
            if (y0 < 0) y0 = 0;
            if (x1 > gw) x1 = gw;
            if (y1 > gh) y1 = gh;
            for (int y = y0; y < y1 && x1 > x0; y++) memset(grid[i] + y * gw + x0, 1, x1 - x0);
        }
    }
    if (kids) XFree(kids);
    for (int i = 0; i < nmons; i++) {
        int size = (mons[i].w / CELL) * (mons[i].h / CELL), free_cells = 0;
        for (int c = 0; c < size; c++) free_cells += !grid[i][c];
        mons[i].seen = free_cells > 0;
        mons[i].visible = free_cells >= needed * size;
    }
}

static int on_battery(void) {
    glob_t g;
    int mains = 0, online = 0;
    if (glob("/sys/class/power_supply/*/type", 0, NULL, &g) == 0) {
        for (size_t i = 0; i < g.gl_pathc; i++) {
            char type[32] = "", path[512];
            FILE *f = fopen(g.gl_pathv[i], "r");
            if (!f) continue;
            if (!fgets(type, sizeof type, f)) type[0] = 0;
            fclose(f);
            if (strncmp(type, "Mains", 5)) continue;
            snprintf(path, sizeof path, "%.*sonline", (int)strlen(g.gl_pathv[i]) - 4, g.gl_pathv[i]);
            if ((f = fopen(path, "r"))) {
                mains = 1;
                if (fgetc(f) == '1') online = 1;
                fclose(f);
            }
        }
        globfree(&g);
    }
    return mains && !online;
}

static int screen_off(void) {
    CARD16 level;
    BOOL enabled;
    int a, b;
    return DPMSQueryExtension(dpy, &a, &b) && DPMSInfo(dpy, &level, &enabled) && enabled &&
           level != DPMSModeOn;
}

/* ---- Main -------------------------------------------------------------- */

static void screenshot(int w, int h, double t, const char *out) {
    Monitor m = {.w = w, .h = h};
    make_target(&m);
    render(&m, t);
    unsigned char *px = malloc((size_t)m.fw * m.fh * 3);
    FILE *f = fopen(out, "wb");
    if (!px || !f) die("cannot write the picture");
    glPixelStorei(GL_PACK_ALIGNMENT, 1);
    glReadPixels(0, 0, m.fw, m.fh, GL_RGB, GL_UNSIGNED_BYTE, px);
    fprintf(f, "P6 %d %d 255\n", m.fw, m.fh);
    for (int y = m.fh - 1; y >= 0; y--) fwrite(px + (size_t)y * m.fw * 3, 3, m.fw, f);
    fclose(f);
    free(px);
}

int main(int argc, char **argv) {
    int fps = 0, battery_fps = 0, shot_w = 0, shot_h = 0, i = 1;
    double shot_t = 0;
    const char *shot = NULL;
    for (; i < argc && !strncmp(argv[i], "--", 2); i++) {
        if (!strcmp(argv[i], "--fps") && i + 1 < argc) fps = atoi(argv[++i]);
        else if (!strcmp(argv[i], "--battery-fps") && i + 1 < argc) battery_fps = atoi(argv[++i]);
        else if (!strcmp(argv[i], "--shot") && i + 4 < argc) {
            shot_w = atoi(argv[++i]);
            shot_h = atoi(argv[++i]);
            shot_t = atof(argv[++i]);
            shot = argv[++i];
        } else die("unknown option");
    }
    if (argc - i != 2 + COLOURS) die("usage: i3-live [options] SCENE GLYPHS COLOUR x16");
    if (shot && (shot_w < 1 || shot_h < 1)) die("bad picture size");

    if (!(dpy = XOpenDisplay(NULL))) die("no X display");
    XSetErrorHandler(ignore_error);
    root = DefaultRootWindow(dpy);
    int want[] = {GLX_RENDER_TYPE, GLX_RGBA_BIT, GLX_DRAWABLE_TYPE, GLX_WINDOW_BIT,
                  GLX_X_VISUAL_TYPE, GLX_TRUE_COLOR, GLX_DOUBLEBUFFER, True, GLX_RED_SIZE, 8,
                  GLX_GREEN_SIZE, 8, GLX_BLUE_SIZE, 8, GLX_ALPHA_SIZE, 0, GLX_DEPTH_SIZE, 0, None};
    int count = 0;
    GLXFBConfig *configs = glXChooseFBConfig(dpy, DefaultScreen(dpy), want, &count), config = 0;
    for (int c = 0; c < count && !visual; c++) {   /* 24 bits: opaque for picom */
        visual = glXGetVisualFromFBConfig(dpy, configs[c]);
        if (visual && visual->depth != 24) { XFree(visual); visual = NULL; }
        config = configs[c];
    }
    if (!visual) die("no OpenGL visual");
    cmap = XCreateColormap(dpy, root, visual->visual, AllocNone);
    PFNGLXCREATECONTEXTATTRIBSARBPROC create = (PFNGLXCREATECONTEXTATTRIBSARBPROC)
        glXGetProcAddressARB((const GLubyte *)"glXCreateContextAttribsARB");
    int attribs[] = {GLX_CONTEXT_MAJOR_VERSION_ARB, 3, GLX_CONTEXT_MINOR_VERSION_ARB, 3,
                     GLX_CONTEXT_PROFILE_MASK_ARB, GLX_CONTEXT_CORE_PROFILE_BIT_ARB, None};
    if (!create || !(ctx = create(dpy, config, NULL, True, attribs))) die("OpenGL 3.3 is needed");

    Window first = make_window(0, 0, 1, 1);        /* never shown */
    glXMakeCurrent(dpy, first, ctx);
    load_scene(argv[i], argv[i + 1], argv + i + 2);
    if (shot) {
        screenshot(shot_w, shot_h, shot_t, shot);
        return 0;
    }

    struct sigaction sa = {.sa_handler = on_signal};
    sigaction(SIGTERM, &sa, NULL);
    sigaction(SIGINT, &sa, NULL);
    if (fps < 1) fps = opt_fps;
    if (fps > 60) fps = 60;
    if (battery_fps < 1) battery_fps = fps / 2 > 8 ? fps / 2 : 8;
    if (battery_fps > fps) battery_fps = fps;

    int rr_event = 0, rr_error;
    XRRQueryExtension(dpy, &rr_event, &rr_error);
    XRRSelectInput(dpy, root, RRScreenChangeNotifyMask);
    XSelectInput(dpy, root, SubstructureNotifyMask);
    find_monitors();

    int battery = on_battery(), off = 0, dirty = 1, layout = 0;
    double t = 100, next = now(), checked = 0, slow = now(), settle = 0, repaint = 0;
    while (!stop) {
        while (XPending(dpy)) {
            XEvent e;
            XNextEvent(dpy, &e);
            if (e.type == rr_event + RRScreenChangeNotify) {
                XRRUpdateConfiguration(&e);
                layout = 1;
            }
            dirty = 1;
        }
        double at = now();
        if (at - slow >= 2) {
            int was = battery;
            slow = at;
            battery = on_battery();
            off = screen_off();
            if (was != battery) dirty = 1;
        }
        if ((dirty || layout) && at - checked >= 0.2) {
            if (layout) find_monitors();
            check_visible(battery ? VISIBLE_BATTERY : VISIBLE_AC);
            checked = at;
            settle = at + SETTLE;
            dirty = layout = 0;
        }
        double step = 1.0 / (battery ? battery_fps : fps);
        int active = 0;
        /* When windows move or the compositor restarts, a paused wallpaper is
         * left with old pixels of those windows: paint its frame again. */
        int again = at < settle && at >= repaint;
        if (again) repaint = at + 0.4;
        if (at >= next || again) {
            for (int m = 0; m < nmons; m++)
                if (!off && (mons[m].visible || !mons[m].drawn || (again && mons[m].seen))) {
                    draw(&mons[m], t);
                    active |= mons[m].visible;
                }
            /* Time stands still while nothing is shown. */
            if (active) t += step;
            if (t > 36000) t = 100;
            next = next + step > at ? next + step : at + step;
        }
        for (int m = 0; m < nmons; m++) active |= !off && mons[m].visible;
        double wait = active ? next - now() : 2;
        if (at < settle && wait > 0.4) wait = 0.4;
        if (dirty && wait > 0.2) wait = 0.2;
        if (wait > 0 && !XPending(dpy)) {
            struct pollfd fd = {.fd = ConnectionNumber(dpy), .events = POLLIN};
            poll(&fd, 1, (int)ceil(wait * 1000));
        }
    }
    drop_monitors();
    XCloseDisplay(dpy);
    return 0;
}
