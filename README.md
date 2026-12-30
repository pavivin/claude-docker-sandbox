# Claude Code Docker sandbox

Run the Claude Code CLI in a Docker container with access to one workspace directory. A host-side terminal relay preserves native text selection and paste, and saves clipboard images into the workspace only when you press Ctrl+V.

## Boundaries

- The workspace (by default `~/Desktop`) and the selected Claude profile are writable in the container. Claude can read, change, and send their contents.
- The host Claude executable and optional minimal Git identity file are read-only. The rest of the host home directory, X11/Wayland sockets, SSH agent, and Docker socket are not mounted.
- The container has Docker bridge networking and can make outbound requests. This setup limits host file access; it does not prevent exfiltration of files or credentials that are intentionally mounted.
- The host user who launches Docker may have broad Docker privileges. The container does not receive the Docker socket.
- The terminal relay handles clipboard images on the host. It does not expose the desktop session to the container. Text selection and wheel scrolling use the terminal's native scrollback, so the launcher selects Claude's classic renderer.

This is a local workstation setup, not a hardened boundary against the host user or a hostile Docker daemon.

## Requirements

Linux, Docker, Python 3, `xclip`, `file`, a local Claude Code binary at `~/.local/bin/claude`, and an existing signed-in Claude profile. The image includes `git`, `git-lfs`, `ripgrep`, `python3`, build tools, and `socat`. Image paste currently supports X11; on Wayland it falls back to Claude's normal Ctrl+V handling.

## Install

```bash
docker build -t claude-sandbox:local docker/
install -d -m 700 ~/.local/share/claude-sandbox/bin
install -m 755 bin/* ~/.local/share/claude-sandbox/bin/
```

Put `~/.local/share/claude-sandbox/bin` before `~/.local/bin` in your `PATH`. For Bash:

```bash
echo 'export PATH="$HOME/.local/share/claude-sandbox/bin:$PATH"' >> ~/.bashrc
```

Start a new shell, enter the workspace, and run `claude`. The wrapper rejects a working directory outside the workspace. Existing Claude sessions keep their old launch environment until restarted.

The launcher expects `~/.claude.json` and `~/.claude` to already exist. Set `CLAUDE_CONFIG_DIR` to use another `.claude*` profile in your home directory. Set `CLAUDE_SANDBOX_ROOT` to a different directory before launching if `~/Desktop` is not the workspace you want to expose. Set `CLAUDE_SANDBOX_CLAUDE_BIN` if the host executable lives elsewhere.

For Git commit identity without mounting your full `~/.gitconfig`, create `~/.local/share/claude-sandbox/gitconfig` containing only `[user]` name and email. This file is optional.

## Host-local proxy (optional)

Some account or API proxy setups listen only on `127.0.0.1` on the host. The container cannot reach that address directly. The optional [systemd bridge](examples/host-proxy-bridge.service) exposes the host proxy through a private Unix socket. Review the proxy's own access policy before enabling it.

```bash
install -m 644 examples/host-proxy-bridge.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now host-proxy-bridge.service
export CLAUDE_SANDBOX_PROXY_SOCKET="${XDG_RUNTIME_DIR}/claude-host-proxy.sock"
```

The example assumes the host proxy listens on port `8787`. Set `CLAUDE_SANDBOX_PROXY_PORT` if Claude needs a different port inside the container. Neither the service nor the socket is needed for ordinary network access.

## Clipboard and scrolling

The default Claude renderer lets the terminal handle wheel scrolling and drag selection. `Ctrl+Shift+C` copies selected text in most Linux terminals. `Ctrl+V` with an X11 clipboard image creates a private image file under `<workspace>/.claude-paste/` and pastes that path into Claude. Other Ctrl+V input passes through unchanged. Clipboard image files remain in the workspace until you remove them.

The terminal relay drops mouse-reporting escape sequences that would prevent native selection. It also disables alternate-scroll, which otherwise turns wheel movement into arrow keys.
