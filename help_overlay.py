#!/usr/bin/env python3
import subprocess
import tempfile
import os

# Define your keybindings with descriptions
KEYBINDINGS = [
    # System Navigation
    ("Super+Enter", "Terminal (alacritty)"),
    ("Super+d", "Rofi launcher"),
    ("Super+Shift+d", "Dmenu run"),
    ("Super+l", "Lock screen"),
    ("Super+Shift+e", "Exit i3"),
    ("Super+Shift+r", "Restart i3"),
    ("Super+Shift+c", "Reload i3 config"),
    
    # Window Management
    ("Super+Shift+q", "Kill window"),
    ("Super+f", "Fullscreen toggle"),
    ("Super+h", "Split horizontal"),
    ("Super+v", "Split vertical"),
    ("Super+s", "Layout stacking"),
    ("Super+w", "Layout tabbed"),
    ("Super+c", "Layout toggle split"),
    ("Super+Shift+space", "Floating toggle"),
    ("Super+space", "Focus mode toggle"),
    ("Super+a", "Focus parent"),
    
    # Navigation
    ("Super+←/→/↑/↓", "Focus window"),
    ("Super+j/k", "Focus left/down"),
    ("Super+Shift+←/→/↑/↓", "Move window"),
    ("Alt+Tab", "Next workspace"),
    ("Alt+Shift+Tab", "Previous workspace"),
    
    # Workspaces
    ("Super+1-10", "Switch to workspace 1-10"),
    ("Super+Shift+1-10", "Move to workspace 1-10"),
    
    # Applications
    ("Super+b", "Google Chrome"),
    ("Super+t", "Telegram"),
    ("Super+e", "Thunar (file manager)"),
    ("Super+p", "Postman"),
    ("Super+Shift+p", "Pavucontrol (audio)"),
    ("Super+Shift+s", "Flameshot GUI"),
    
    # Wallpaper Controls
    ("Super+Shift+w", "Wallpaper GUI"),
    ("Super+Ctrl+→", "Next wallpaper"),
    ("Super+Ctrl+←", "Previous wallpaper"),
    ("Super+F5 / Shift+F5", "Moving wallpaper: pick / on-off"),
    
    # Volume Keys
    ("XF86AudioRaiseVolume", "Volume up 5%"),
    ("XF86AudioLowerVolume", "Volume down 5%"),
    ("XF86AudioMute", "Toggle mute"),
    ("XF86AudioMicMute", "Toggle mic mute"),
    
    # Brightness Keys
    ("XF86MonBrightnessUp", "Brightness up 10%"),
    ("XF86MonBrightnessDown", "Brightness down 10%"),
    
    # Screenshots
    ("Print", "Screenshot (full)"),
    ("Super+Print", "Screenshot (area)"),
    
    # Resize Mode
    ("Super+r", "Enter resize mode"),
    ("(In resize mode) ←/→/↑/↓", "Resize window"),
    ("(In resize mode) Enter/Esc", "Exit resize mode"),
]

def create_help_overlay():
    # Create HTML content
    html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>i3 Keybindings Help</title>
    <style>
        body {{
            font-family: 'Noto Sans', sans-serif;
            background: rgba(40, 40, 40, 0.95);
            color: #ffffff;
            margin: 0;
            padding: 0;
            height: 100vh;
            overflow-y: auto;
            border-radius: 12px;
            border: 2px solid #b16286;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
        }}
        h1 {{
            text-align: center;
            color: #ffffff;
            margin-bottom: 30px;
            font-size: 2.5em;
            border-bottom: 2px solid #b16286;
            padding-bottom: 15px;
        }}
        .grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(400px, 1fr));
            gap: 15px;
            margin-bottom: 20px;
        }}
        .category {{
            background: rgba(50, 50, 50, 0.8);
            border: 1px solid #b16286;
            border-radius: 8px;
            padding: 15px;
            transition: all 0.2s ease;
        }}
        .category:hover {{
            background: rgba(177, 98, 134, 0.2);
            border-color: #d3869b;
        }}
        .category h2 {{
            color: #ffffff;
            margin-top: 0;
            margin-bottom: 15px;
            font-size: 1.3em;
        }}
        .keybinding {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 8px 0;
            border-bottom: 1px solid rgba(177, 98, 134, 0.3);
            transition: all 0.2s ease;
        }}
        .keybinding:last-child {{
            border-bottom: none;
        }}
        .keybinding:hover {{
            background: rgba(177, 98, 134, 0.1);
            border-radius: 4px;
            padding-left: 8px;
            padding-right: 8px;
        }}
        .key {{
            background: #b16286;
            color: #ffffff;
            padding: 4px 8px;
            border-radius: 4px;
            font-weight: bold;
            font-size: 0.9em;
            min-width: 150px;
            text-align: center;
            transition: all 0.2s ease;
        }}
        .key:hover {{
            background: #d3869b;
            transform: scale(1.05);
        }}
        .description {{
            color: #ffffff;
            margin-left: 15px;
            flex: 1;
        }}
        .close-hint {{
            text-align: center;
            color: #ffffff;
            margin-top: 20px;
            font-style: italic;
            opacity: 0.8;
        }}
        .search-bar {{
            width: 100%;
            padding: 12px;
            margin-bottom: 20px;
            background: rgba(29, 32, 33, 0.8);
            border: 2px solid #b16286;
            border-radius: 8px;
            color: #ffffff;
            font-size: 16px;
            font-family: 'Noto Sans', sans-serif;
            outline: none;
        }}
        .search-bar:focus {{
            border-color: #d3869b;
            background: rgba(177, 98, 134, 0.1);
        }}
        .search-bar::placeholder {{
            color: rgba(255, 255, 255, 0.5);
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1>🔧 i3 Keybindings Reference</h1>
        
        <input type="text" class="search-bar" placeholder="🔍 Search keybindings..." id="searchInput">
        
        <div class="grid" id="keybindingGrid">
            <div class="category">
                <h2>🖥️ System & Navigation</h2>
"""

    # Add system keybindings
    system_keys = [
        ("Super+Enter", "Terminal (alacritty)"),
        ("Super+d", "Rofi launcher"),
        ("Super+Shift+d", "Dmenu run"),
        ("Super+l", "Lock screen"),
        ("Super+Shift+e", "Exit i3"),
        ("Super+Shift+r", "Restart i3"),
        ("Super+Shift+c", "Reload i3 config"),
        ("Alt+Tab", "Next workspace"),
        ("Alt+Shift+Tab", "Previous workspace"),
    ]
    
    for key, desc in system_keys:
        html_content += f"""
                <div class="keybinding">
                    <span class="key">{key}</span>
                    <span class="description">{desc}</span>
                </div>
"""
    
    html_content += """
            </div>
            
            <div class="category">
                <h2>🪟 Window Management</h2>
"""
    
    # Add window management keybindings
    window_keys = [
        ("Super+Shift+q", "Kill window"),
        ("Super+f", "Fullscreen toggle"),
        ("Super+h", "Split horizontal"),
        ("Super+v", "Split vertical"),
        ("Super+s", "Layout stacking"),
        ("Super+w", "Layout tabbed"),
        ("Super+c", "Layout toggle split"),
        ("Super+Shift+space", "Floating toggle"),
        ("Super+space", "Focus mode toggle"),
        ("Super+a", "Focus parent"),
    ]
    
    for key, desc in window_keys:
        html_content += f"""
                <div class="keybinding">
                    <span class="key">{key}</span>
                    <span class="description">{desc}</span>
                </div>
"""
    
    html_content += """
            </div>
            
            <div class="category">
                <h2>🎯 Navigation & Movement</h2>
"""
    
    # Add navigation keybindings
    nav_keys = [
        ("Super+←/→/↑/↓", "Focus window"),
        ("Super+j/k", "Focus left/down"),
        ("Super+Shift+←/→/↑/↓", "Move window"),
        ("Super+r", "Enter resize mode"),
        ("(Resize mode) Arrows", "Resize window"),
        ("(Resize mode) Esc", "Exit resize mode"),
    ]
    
    for key, desc in nav_keys:
        html_content += f"""
                <div class="keybinding">
                    <span class="key">{key}</span>
                    <span class="description">{desc}</span>
                </div>
"""
    
    html_content += """
            </div>
            
            <div class="category">
                <h2>📱 Applications</h2>
"""
    
    # Add application keybindings
    app_keys = [
        ("Super+b", "Google Chrome"),
        ("Super+t", "Telegram"),
        ("Super+e", "Thunar (file manager)"),
        ("Super+p", "Postman"),
        ("Super+Shift+p", "Pavucontrol (audio)"),
        ("Super+Shift+s", "Flameshot GUI"),
        ("Super+Shift+w", "Wallpaper GUI"),
        ("Super+Ctrl+→", "Next wallpaper"),
        ("Super+Ctrl+←", "Previous wallpaper"),
        ("Super+F5 / Shift+F5", "Moving wallpaper: pick / on-off"),
    ]
    
    for key, desc in app_keys:
        html_content += f"""
                <div class="keybinding">
                    <span class="key">{key}</span>
                    <span class="description">{desc}</span>
                </div>
"""
    
    html_content += """
            </div>
            
            <div class="category">
                <h2>🔊 Media & Hardware</h2>
"""
    
    # Add media/hardware keybindings
    media_keys = [
        ("XF86AudioRaiseVolume", "Volume up 5%"),
        ("XF86AudioLowerVolume", "Volume down 5%"),
        ("XF86AudioMute", "Toggle mute"),
        ("XF86AudioMicMute", "Toggle mic mute"),
        ("XF86MonBrightnessUp", "Brightness up 10%"),
        ("XF86MonBrightnessDown", "Brightness down 10%"),
        ("Print", "Screenshot (full)"),
        ("Super+Print", "Screenshot (area)"),
    ]
    
    for key, desc in media_keys:
        html_content += f"""
                <div class="keybinding">
                    <span class="key">{key}</span>
                    <span class="description">{desc}</span>
                </div>
"""
    
    html_content += """
            </div>
            
            <div class="category">
                <h2>💼 Workspaces</h2>
"""
    
    # Add workspace keybindings
    workspace_keys = [
        ("Super+1-10", "Switch to workspace 1-10"),
        ("Super+Shift+1-10", "Move to workspace 1-10"),
    ]
    
    for key, desc in workspace_keys:
        html_content += f"""
                <div class="keybinding">
                    <span class="key">{key}</span>
                    <span class="description">{desc}</span>
                </div>
"""
    
    html_content += f"""
            </div>
        </div>
        
        <div class="close-hint">
            Press Super+Shift+H again or Esc to close this help window
        </div>
    </div>
    
    <script>
        // Close on Escape key
        document.addEventListener('keydown', function(event) {{
            if (event.key === 'Escape') {{
                window.close();
            }}
        }});
        
        // Close on Super+H
        document.addEventListener('keydown', function(event) {{
            if (event.metaKey || event.ctrlKey) {{
                if (event.key === 'h' || event.key === 'H') {{
                    window.close();
                }}
            }}
        }});
        
        // Search functionality
        const searchInput = document.getElementById('searchInput');
        const keybindingGrid = document.getElementById('keybindingGrid');
        const allKeybindings = document.querySelectorAll('.keybinding');
        
        searchInput.addEventListener('input', function() {{
            const searchTerm = searchInput.value.toLowerCase();
            
            allKeybindings.forEach(function(keybinding) {{
                const keyText = keybinding.querySelector('.key').textContent.toLowerCase();
                const descText = keybinding.querySelector('.description').textContent.toLowerCase();
                const categoryText = keybinding.closest('.category').querySelector('h2').textContent.toLowerCase();
                
                if (keyText.includes(searchTerm) || descText.includes(searchTerm) || categoryText.includes(searchTerm)) {{
                    keybinding.style.display = 'flex';
                    keybinding.closest('.category').style.display = 'block';
                }} else {{
                    keybinding.style.display = 'none';
                }}
            }});
            
            // Hide empty categories
            document.querySelectorAll('.category').forEach(function(category) {{
                const visibleKeybindings = category.querySelectorAll('.keybinding[style="display: flex;"]');
                if (visibleKeybindings.length === 0) {{
                    category.style.display = 'none';
                }} else {{
                    category.style.display = 'block';
                }}
            }});
        }});
        
        // Focus search bar on load
        searchInput.focus();
    </script>
</body>
</html>
"""

    # Create temporary HTML file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False) as f:
        f.write(html_content)
        temp_file = f.name

    try:
        # Open in browser (likely Firefox or Chrome)
        subprocess.run(['firefox', temp_file], check=False)
        # Alternative browsers if firefox fails
        subprocess.run(['google-chrome', temp_file], check=False)
        subprocess.run(['chromium', temp_file], check=False)
    except:
        pass

if __name__ == "__main__":
    create_help_overlay()
