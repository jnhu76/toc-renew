#!/bin/bash
# Fix the /usr/bin/zsh symlink so the Bash tool works
# Run this from a working terminal (Windows Terminal, PowerShell, or WSL directly)

set -e

echo "Checking current shell..."
echo "SHELL=$SHELL"
ls -la /usr/bin/zsh 2>&1 || echo "/usr/bin/zsh does not exist"
ls -la /bin/zsh 2>&1 || echo "/bin/zsh does not exist"
ls -la /bin/bash 2>&1 || echo "/bin/bash does not exist"

echo ""
echo "Creating symlink: /usr/bin/zsh -> /bin/bash"
if [ -e /usr/bin/zsh ]; then
    echo "/usr/bin/zsh already exists, removing first"
    sudo rm -f /usr/bin/zsh
fi
sudo ln -sf /bin/bash /usr/bin/zsh

echo ""
echo "Verifying..."
ls -la /usr/bin/zsh
echo ""
echo "Done! You should now be able to run Bash commands in this session."
