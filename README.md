# Claude Code Docker sandbox

Run the Claude Code CLI in a Docker container with access to one workspace directory. A host-side terminal relay preserves native text selection and paste, and saves clipboard images into the workspace only when you press Ctrl+V.

## Boundaries

- The workspace (by default `~/Desktop`) and the selected Claude profile are writable in the container. Claude can read, change, and send their contents.
- The host Claude executable and optional minimal Git identity file are read-only. The rest of the host home directory, X11/Wayland sockets, SSH agent, and Docker socket are not mounted.
- The container has Docker bridge networking and can make outbound requests. This setup limits host file access; it does not prevent exfiltration of files or credentials that are intentionally mounted.
- The host user who launches Docker may have broad Docker privileges. The container does not receive the Docker socket.
- The terminal relay handles clipboard images on the host. It does not expose the desktop session to the container. Text selection and wheel scrolling use the terminal's native scrollback, so the launcher selects Claude's classic renderer.
- Updates are disabled inside the container because the host binary is read-only there. Update the host installation instead.

This is a local workstation setup, not a hardened boundary against the host user or a hostile Docker daemon.

## How it works

```mermaid
flowchart LR
    User[Host terminal] --> Relay[Terminal relay]
    Relay --> Claude[Claude in Docker]
    Relay --> Clipboard[Host clipboard image helper]
    Clipboard --> Workspace[Allowed workspace]
    Claude --> Workspace
    Claude --> Profile[Selected Claude profile]
    Claude --> Network[Docker bridge network]
    Claude -->|allowlisted Git push| Socket[Private Unix socket]
    Socket --> Broker[Host push broker]
    Broker --> Mirror[Host-private Git mirror]
    Mirror -->|host gh credentials| GitHub[GitHub]
    Claude -->|allowlisted start/status| TaskSocket[Private task socket]
    TaskSocket --> TaskBroker[Host task broker]
    TaskBroker --> Units[Allowlisted systemd user services]
    Claude -. optional .-> Proxy[Host-local proxy bridge]
```

## Requirements

Linux, Docker, Python 3, `xclip`, `file`, a local Claude Code binary at `~/.local/bin/claude`, and an existing signed-in Claude profile. The image includes `git`, `git-lfs`, `ripgrep`, `python3`, build tools, and `socat`. Image paste currently supports X11; on Wayland it falls back to Claude's normal Ctrl+V handling. The optional Git push broker also needs `gh` authenticated on the host.

## Tested system

This setup has been exercised on the following workstation. Other Linux distributions and terminals have not been verified yet.

| Component | Tested version |
| --- | --- |
| Host | Linux Mint 22.3 (Zena), x86_64; kernel 7.0.0-56-generic |
| Desktop and terminal | X11; GNOME Terminal 3.52.0 with VTE 0.76.0 |
| Docker | Engine 29.10.2; Ubuntu 24.04 container image |
| Host tools | Python 3.12.3, Git 2.43.0, xclip 0.13, systemd 255 |
| Claude Code | Native CLI 2.1.358 |

## Docker overhead measured on this workstation

Measurements on 2026-12-30, with Docker's layers already cached:

| Probe | Result |
| --- | --- |
| Current Ubuntu image | 511 MB reported image size |
| Equivalent tools on `python:3.12-slim-bookworm` | 480 MB; 31 MB smaller |
| Warm `docker run --rm --init … true`, five runs | 0.286 s median on Ubuntu; 0.271 s on slim |
| Full sandbox launcher running `claude --version`, five runs | 0.384 s median |
| Ten idle containers with init, shell, and socat | 12.9 MiB total container memory reported by Docker |

The idle probe excludes Claude's own memory and the host's Docker shim processes. Image layers are shared among containers, so ten sessions do not use ten copies of the 511 MB image. The slim base saved about 6% of image size without a meaningful startup improvement; the current Ubuntu base retains the tested toolchain. GCC, G++, and their development libraries account for much of the remaining image size, but removing them would break native builds inside Claude sessions.

The Dockerfile already installs packages in one cached layer and removes APT indexes. A repeated build reused that layer. Multi-stage would not reduce this image: it builds no artifact to copy, and the installed tools are needed at runtime. A BuildKit download cache could help when the package list changes, but would not reduce container memory or the final image. For security updates, rebuild deliberately with `docker build --pull --no-cache -t claude-sandbox:local docker/`; ordinary cached builds do not refresh APT packages.

## Install

```bash
docker build -t claude-sandbox:local docker/
install -d -m 700 ~/.local/share/claude-sandbox/bin
install -m 755 bin/* ~/.local/share/claude-sandbox/bin/
```

Configure the one directory Claude may access. The file stays on the host and is not mounted into Docker:

```bash
install -d -m 700 ~/.config/claude-sandbox
install -m 600 examples/config.json.example ~/.config/claude-sandbox/config.json
${EDITOR:-vi} ~/.config/claude-sandbox/config.json
```

Set `workspace` to an existing directory, for example `~/projects`. The default is `~/Desktop` if the config file is absent. `CLAUDE_SANDBOX_ROOT` overrides the file for one launch. The launcher rejects the home directory and its parents as overly broad workspace roots.

Put `~/.local/share/claude-sandbox/bin` before `~/.local/bin` in your `PATH`. For Bash:

```bash
echo 'export PATH="$HOME/.local/share/claude-sandbox/bin:$PATH"' >> ~/.bashrc
```

Start a new shell, enter the workspace, and run `claude`. The wrapper rejects a working directory outside the workspace. Existing Claude sessions keep their old launch environment until restarted.

Run `claude-host` from a host terminal when a task needs host tools or credentials. It starts the
native Claude CLI with the same profile environment and full host access. An already running
container keeps its original mounts; exit that session and start `claude-host` to switch.

The launcher expects `~/.claude.json` and `~/.claude` to already exist. Set `CLAUDE_CONFIG_DIR` to use another `.claude*` profile in your home directory. Set `CLAUDE_SANDBOX_CLAUDE_BIN` if the host executable lives elsewhere.

For Git commit identity without mounting your full `~/.gitconfig`, create `~/.local/share/claude-sandbox/gitconfig` containing only `[user]` name and email. This file is optional.

## Git push without container credentials

An ordinary `git push` inside the container cannot use host GitHub credentials. For selected repositories, the host push broker accepts a Git bundle over a private Unix socket, imports it into a host-private bare mirror, and pushes to the configured GitHub repository using the host's `gh` login. It never sends the token or the host's Git config into Docker.

Create an allowlist outside the workspace. Replace the example path and repository name with your own:

```bash
install -d -m 700 ~/.config/claude-sandbox
install -m 600 examples/git-push.json.example ~/.config/claude-sandbox/git-push.json
${EDITOR:-vi} ~/.config/claude-sandbox/git-push.json
gh auth login
install -m 644 examples/claude-git-push.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now claude-git-push.service
export CLAUDE_SANDBOX_GIT_PUSH_SOCKET="${XDG_RUNTIME_DIR}/claude-git-push.sock"
```

Set the socket variable in your shell startup file if you want it for every session. Restart Claude after changing the launcher environment. Inside an allowlisted repository and branch prefix, `git push origin <branch>`, `git push`, `git push -u origin <branch>`, and `git push --dry-run origin <branch>` use the broker. The broker refuses other repositories, branches outside the configured prefixes, remote URLs, multiple refspecs, force pushes, tags, and deletion. Its socket grants push authority to the allowlisted repositories and branch prefixes, so keep the host allowlist and socket private.

For other Git commands, the container runs its own `git`. GitHub issue and PR commands are not proxied; run `gh` on the host for now.

## Run selected host tasks

The host task broker can start or inspect explicitly listed systemd **user services**. It cannot run arbitrary shell commands. This lets a sandboxed Claude start a host job that needs credentials or tools which are deliberately unavailable in Docker. The broker returns only systemd state; the job keeps its own output files and logs.

Create a private allowlist and replace `example.service` with a user service you already maintain:

```bash
install -d -m 700 ~/.config/claude-sandbox
install -m 600 examples/host-tasks.json.example ~/.config/claude-sandbox/host-tasks.json
${EDITOR:-vi} ~/.config/claude-sandbox/host-tasks.json
install -m 644 examples/claude-host-task.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now claude-host-task.service
export CLAUDE_SANDBOX_TASK_SOCKET="${XDG_RUNTIME_DIR}/claude-host-task.sock"
```

Start a new Claude session after setting the socket variable. In the container, `claude-host-task status example` shows the service state and `claude-host-task start example` queues the service on the host. A `start` response confirms that systemd accepted the request; check `status` later for the job result. The host allowlist specifies which task names map to which units and whether `start` is permitted. The socket and allowlist are private to the host user.

If Claude Code's tool permissions block the command, add only the exact command rules you want to the project's `.claude/settings.local.json`:

```json
{
  "permissions": {
    "allow": [
      "Bash(claude-host-task status example)",
      "Bash(claude-host-task start example)"
    ]
  }
}
```

Claude Code ignores local permission rules until you accept its trust dialog for that project. Grant `start` only for jobs you are willing to let Claude trigger without another prompt.

## Updates

The container sets `DISABLE_UPDATES=1`. Run `~/.local/bin/claude update` in a host terminal to update the read-only binary used by new containers. `claude doctor` may still show the date of an old failed update attempt; check its current `Auto-updates` line to see whether updates are disabled inside the sandbox.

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

## Current status

| Capability | Status |
| --- | --- |
| Claude CLI, one configurable workspace, terminal text selection and wheel scroll | Working in the classic renderer |
| X11 clipboard image paste with Ctrl+V | Working; creates a file in the workspace |
| Git branch push over HTTPS | Available only through the configured host broker and allowlist |
| Starting and checking host user services | Status checked from Docker; start limited to units in the private task allowlist |
| Host-local HTTP proxy | Optional bridge; configure it when your account setup requires it |
| Wayland clipboard image paste | Not implemented |
| `gh` issues and PRs, direct SSH/SFTP, cloud credentials and host Docker commands | Not exposed to the container |
| Claude auto-update inside Docker | Disabled; update the host binary |

## Backlog

| Priority | Work | Why |
| --- | --- | --- |
| 1 | Make installation and host-specific overrides reproducible from this repository | The tested workstation still has a locally customized launcher; copying updates by hand can leave it behind. |
| 1 | Add Wayland image paste through a host helper | Ctrl+V with an image is currently verified only on X11. |
| 2 | Add scoped GitHub issue and PR operations | `git push` works through the broker, but `gh` commands still need a host terminal. |
| 2 | Add scoped direct SSH/SFTP or cloud operations where a host user service does not fit | Those credentials remain outside the container. |
| 3 | Test real terminal selection, scrolling, and image paste automatically | Current automated tests cover terminal sequences; interactive behavior was checked manually. |
| 3 | Support several separate workspace roots | The config currently permits one directory tree at a time. |
