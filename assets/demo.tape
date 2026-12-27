# VHS tape for context-xray demo
# Run from a sample project directory with: vhs /path/to/assets/demo.tape

Output assets/demo.gif

Require context-xray

Set Shell "bash"
Set FontFamily "JetBrains Mono"
Set FontSize 14
Set Width 1040
Set Height 840
Set Padding 20
Set Margin 14
Set MarginFill "#05070d"
Set BorderRadius 10
Set WindowBar Colorful
Set WindowBarSize 36
Set Framerate 20
Set TypingSpeed 45ms

Set Theme { "name": "Obsidian", "black": "#090d16", "red": "#f43f5e", "green": "#10b981", "yellow": "#f59e0b", "blue": "#38bdf8", "magenta": "#a78bfa", "cyan": "#22d3ee", "white": "#e2e8f0", "brightBlack": "#475569", "brightRed": "#fb7185", "brightGreen": "#34d399", "brightYellow": "#fbbf24", "brightBlue": "#7dd3fc", "brightMagenta": "#c4b5fd", "brightCyan": "#67e8f9", "brightWhite": "#f8fafc", "background": "#090d16", "foreground": "#e2e8f0", "selection": "#1e293b", "cursor": "#22d3ee" }

Hide
Type `export PS1="\[\e[1;36m\]acme-app\[\e[0m\] \[\e[1;33m\]$\[\e[0m\] "`
Enter
Type "clear"
Enter
Sleep 400ms
Show

Sleep 500ms

# 1. Scan the project — reveal bloated lockfiles & low Health Score
Type "context-xray scan"
Enter
Sleep 3.8s

Ctrl+L
Sleep 400ms

# 2. Audit AI rule files — catch duplicate instructions
Type "context-xray rules"
Enter
Sleep 3s

Ctrl+L
Sleep 400ms

# 3. Auto-generate optimized .claudeignore & .cursorignore
Type "context-xray fix --apply"
Enter
Sleep 3.2s

Ctrl+L
Sleep 400ms

# 4. Re-scan — Health Score jumps to 92/100 (A) with 0% waste
Type "context-xray scan"
Enter
Sleep 4.2s
