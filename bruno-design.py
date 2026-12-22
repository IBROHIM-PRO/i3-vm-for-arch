#!/usr/bin/env python3
"""Start Bruno with its "Dark" theme painted in the desktop design.

Bruno has no custom themes. This starts it with a private debugging pipe (two
inherited file descriptors, no network port) and, while its page loads, hands
the built-in dark theme through a colour translator. Bruno's files are not
modified; if an update changes the code, Bruno simply opens as usual.
"""
import base64
import json
import os
import re
import subprocess
import sys
from pathlib import Path

PROGRAM = "/opt/Bruno/bruno"
COLOURS = Path.home() / ".local/share/i3-themes/apps/bruno.json"
# {light:a,dark:b,"light-monochrome":… is the table of built-in themes.
THEMES = re.compile(rb'(\{light:[\w$]+,dark:)([\w$]+)(,"light-monochrome":)')


def patch(body: bytes, colours: dict) -> bytes | None:
    """Wrap the dark theme; None when this file has no theme table."""
    import apptheme
    if not THEMES.search(body):
        return None
    # The same translation as apptheme.translate, in the page's language.
    js = """(t=>{const C=%s,R=%s,H=%s,x=document.createElement("canvas").getContext("2d");
const p=s=>[1,3,5].map(i=>parseInt(s.substr(i,2),16)/255),L=c=>.299*c[0]+.587*c[1]+.114*c[2],
B=(a,b,t)=>a.map((v,i)=>v+(b[i]-v)*t);
const T=s=>{x.fillStyle="#010203";x.fillStyle=s;let f=x.fillStyle;if(f==="#010203")return s;let a=1;
const m=f.match(/^rgba\\((\\d+), (\\d+), (\\d+), ([\\d.]+)\\)$/);
if(m){a=+m[4];f="#"+m.slice(1,4).map(v=>(+v).toString(16).padStart(2,"0")).join("")}
if(!/^#[0-9a-f]{6}$/.test(f))return s;
const c=p(f),h=Math.max(...c),l=Math.min(...c),d=h-l;let r;
if(d<.13){const v=(h+l)/2;for(let i=0;i<R.length-1;i++)if(v<=R[i+1][0]){
r=B(p(C[R[i][1]]),p(C[R[i+1][1]]),(v-R[i][0])/(R[i+1][0]-R[i][0]));break}}
else{let u=h===c[0]?((c[1]-c[2])/d+6)%%6:h===c[1]?(c[2]-c[0])/d+2:(c[0]-c[1])/d+4;u*=60;
const A=p(C[H.find(e=>u<e[0])[1]]),b=p(C.bg0h),t=p(C.fg),s=L(t)-L(b)||1,w=Math.min(1,L(c)*1.1),q=(L(A)-L(b))/s;
r=w<=q?B(b,A,w/q):B(A,t,q<1?(w-q)/(1-q)*.6:0)}
r=r.map(v=>Math.round(Math.min(1,Math.max(0,v))*255));
return a<1?`rgba(${r.join(", ")}, ${a})`:"#"+r.map(v=>v.toString(16).padStart(2,"0")).join("")};
const W=o=>typeof o==="string"?(/^(#|rgb|hsl)/.test(o)?T(o):o):Array.isArray(o)?o.map(W):
o&&typeof o==="object"?Object.fromEntries(Object.entries(o).map(([k,v])=>[k,W(v)])):o;
try{return W(t)}catch(e){return t}})""" % (
        json.dumps(colours), json.dumps(apptheme.RAMP), json.dumps(apptheme.HUES))
    return THEMES.sub(lambda m: m[1] + js.encode() + b"(" + m[2] + b")" + m[3], body, count=1)


def main() -> None:
    args = [PROGRAM, *sys.argv[1:]]
    try:
        colours = json.loads(COLOURS.read_text())
    except (OSError, ValueError):
        os.execv(PROGRAM, args)

    to_read, to_write = os.pipe()           # Bruno reads commands
    from_read, from_write = os.pipe()       # Bruno writes answers

    def descriptors() -> None:              # it expects exactly 3 and 4
        a, b = os.dup(to_read), os.dup(from_write)
        a, b = (os.dup(fd) if fd in (3, 4) else fd for fd in (a, b))
        a, b = (os.dup(fd) if fd in (3, 4) else fd for fd in (a, b))
        os.dup2(a, 3)
        os.dup2(b, 4)

    process = subprocess.Popen([PROGRAM, "--remote-debugging-pipe", *sys.argv[1:]],
                               close_fds=False, preexec_fn=descriptors)
    os.close(to_read)
    os.close(from_write)
    counter = 0

    def send(method: str, params: dict | None = None, session: str = "") -> int:
        nonlocal counter
        counter += 1
        message = {"id": counter, "method": method, "params": params or {}}
        if session:
            message["sessionId"] = session
        data = json.dumps(message).encode() + b"\0"
        while data:
            data = data[os.write(to_write, data):]
        return counter

    def messages():
        buffer = bytearray()
        while chunk := os.read(from_read, 1 << 20):
            start = len(buffer)
            buffer += chunk
            while (end := buffer.find(b"\0", start)) >= 0:
                yield json.loads(buffer[:end])
                del buffer[:end + 1]
                start = 0

    bodies = {}
    try:
        send("Target.setAutoAttach", {"autoAttach": True, "waitForDebuggerOnStart": True,
                                      "flatten": True})
        for message in messages():
            method, params = message.get("method"), message.get("params", {})
            session = message.get("sessionId", "")
            if method == "Target.attachedToTarget":
                session = params["sessionId"]
                if params["targetInfo"]["type"] == "page":
                    send("Fetch.enable", {"patterns": [
                        {"urlPattern": "*static/js/index*.js", "requestStage": "Response"}]}, session)
                send("Runtime.runIfWaitingForDebugger", session=session)
            elif method == "Fetch.requestPaused":
                request = send("Fetch.getResponseBody", {"requestId": params["requestId"]}, session)
                bodies[request] = (session, params)
            elif message.get("id") in bodies:
                session, params = bodies.pop(message["id"])
                result = message.get("result", {})
                body = result.get("body", "")
                raw = base64.b64decode(body) if result.get("base64Encoded") else body.encode()
                new = patch(raw, colours)
                if new is None:
                    send("Fetch.continueRequest", {"requestId": params["requestId"]}, session)
                else:
                    send("Fetch.fulfillRequest", {
                        "requestId": params["requestId"], "responseCode": 200,
                        "responseHeaders": [{"name": "Content-Type",
                                             "value": "text/javascript; charset=utf-8"}],
                        "body": base64.b64encode(new).decode()}, session)
    except (OSError, ValueError) as error:
        print(f"bruno-design: {error}", file=sys.stderr)
    sys.exit(process.wait())


if __name__ == "__main__":
    main()
