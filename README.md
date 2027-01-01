![Claude Coding Agent — a Linux desktop client for Claude Agent SDK sessions](docs/banner.svg)

<p align="center">
  <a href="#install">Install</a> &nbsp; · &nbsp;
  <a href="#use-your-100-monthly-api-credit">Use your $100 credit</a> &nbsp; · &nbsp;
  <a href="#resume-a-session">Resume a session</a> &nbsp; · &nbsp;
  <a href="#automatic-delegation">Automatic delegation</a>
</p>

Resume a local Claude Code conversation, keep its model, and ask the parent agent to coordinate code review and testing. Follow the replies, interrupt work and track estimated costs in one Linux desktop window.

> **On Claude Max?** Eligible subscribers can use Anthropic’s **$100 monthly API credit** here. This independent client runs the Claude Agent SDK locally with your own API key. Anthropic provides the credit through your linked Console organization.

![Demo conversation in the Linux app showing a parent agent coordinating review and test feedback on a pagination bug](docs/workspace.png)

*Example conversation with simulated replies and cost.*

## Install

Use a Linux desktop with Git, Python 3.11 or newer and the Python venv module. Run as your normal user.

```bash
git clone https://github.com/fro0m/claude-coding-agent.git
cd claude-coding-agent
bash setup.sh
./run.sh
```

Setup installs PySide6, the Claude Agent SDK and keyring in a project-local virtual environment. For later launches, run `./run.sh`. If Qt has trouble with graphics drivers, try `QT_QUICK_BACKEND=software ./run.sh`.

## Use your $100 monthly API credit

[Anthropic’s eligibility and billing guide](https://support.claude.com/en/articles/17154008-monthly-api-credits-for-max-ultra-and-team-plans) confirms that self-run Agent SDK requests qualify when authenticated with an API key from your linked organization. The $100 amount applies to Max. Ultra and Team have different allowances. Pro is ineligible.

1. **Claim the credit.** After seven days on an eligible Max plan, open [Claude billing settings](https://claude.ai/settings/billing) in a browser. Under **API credits**, choose **Link organization**. Select or create a Console organization, review the terms and confirm. You need Owner, Admin or Billing access in Console. Choose carefully because switching organizations later requires support.
2. **Check the balance.** Open [Claude Console](https://platform.claude.com/), select that same organization and verify the credit in Billing. Review workspace spending limits and auto-reload. You can use the credit without adding a payment card.
3. **Create an API key** in the linked organization’s [API Keys](https://platform.claude.com/settings/keys) settings. A dedicated workspace makes spending easier to track. Keep the key private.
4. **Connect the app.** Choose a trusted project folder. Paste the key into the masked field or launch with `ANTHROPIC_API_KEY` already set and leave the field blank. Leave **Override API workspace** off for a workspace-scoped key. For an organization key that requires a workspace, enable it and enter the corresponding `wrkspc_` ID.
5. **Verify with a small request.** Start a new session, set **Child sessions** to **Off**, leave **Auto wake** off and send “Reply with OK only.” Check usage in the linked Console organization before resuming a long conversation. **Online** means the SDK started. The first request tests API access.

> [!IMPORTANT]
> Anthropic applies eligible monthly credits before purchased credits. Unused credit expires each billing cycle. After depletion, purchased credits, auto-reload or invoicing can continue to fund requests. Otherwise requests stop. The app displays SDK cost estimates, not your credit balance. Check Console for actual usage.

The credit covers this app’s API calls. It does not extend interactive Claude Code or Claude Desktop subscription limits. Resuming a transcript here starts new API-billed work. [See Anthropic’s plan announcement](https://claude.com/changelog/monthly-api-credits-max-team).

## Resume a session

1. Stop other clients writing to the conversation. Back up important local history under `~/.claude/projects`. The app’s locks coordinate only its own instances.
2. Enter the original project directory and click **Browse** to search saved sessions, or paste the session UUID. Leave the ID blank for a fresh conversation.
3. Leave **Model override** blank. Each resumed session uses its last recorded assistant model, skipping synthetic errors and side conversations. A new parent uses the SDK default. Enter a model ID to override the group for this connection.
4. Click **Connect**. The app previews up to 30 recent messages. Long transcripts can trigger costly compaction. Wait for active work to finish and disconnect before reopening the session elsewhere.

Only standalone local Claude Code transcripts can be resumed. Cloud-only sessions, regular Claude chats and running background jobs cannot be imported.

### Search local history

- **Browse** searches the project by session title, UUID or message text. Select a result while disconnected to fill the parent ID.
- **Search history** or **Ctrl+F** searches saved user and assistant messages in the selected session, including older messages outside the preview. Select a match to read or copy the message. Switch to **All sessions** to search the project without interrupting work.
- Searches run locally, newest messages first, and display up to 250 matches. Refine the query to narrow results. Search reads the transcript on disk and can show older branches. It skips tool payloads, thinking blocks and side conversations.

### Continue in Claude Desktop

The SDK resumes the original session ID with forking disabled. After each successful turn, the app looks for the assistant reply UUID in the native Claude Code transcript under `~/.claude/projects` (or `CLAUDE_CONFIG_DIR`). **Saved locally** confirms the parent reply is present. **Save unconfirmed** pauses automation. Check the transcript before retrying.

Turn off **Auto wake**, wait for work to finish, then choose **Disconnect**. Once offline, click **Open in Desktop**. This runs [Claude Code’s Desktop command](https://code.claude.com/docs/en/cli-reference) in the original project folder.

```bash
claude --desktop --resume <session-uuid>
```

Use a Claude CLI with Desktop support, a compatible Desktop installation, the same local history and a Claude subscription sign-in. Desktop has its own billing and permissions. The app does not forward API credentials or edit Desktop’s private session database.

## Automatic delegation

Keep **Child sessions → Automatic** and message **parent**. Try this prompt.

> Review the current diff. Ask review to check edge cases and tests to identify gaps in coverage. Keep the review read-only and summarize both reports.

The parent decides when to delegate. The **review** and **tests** sessions start on demand, inherit the parent model and use the same project folder. Their reports return to the parent automatically. Automatic children start fresh on reconnect. To avoid conflicting edits, assign separate files or use worktrees.

| Control | What it does |
| --- | --- |
| **To** | Address a session directly. Direct child replies stay in the window without triggering another parent turn. |
| **Auto wake** | Send the configured prompt to the idle parent at the set interval while the app is connected and awake. Missed checks do not accumulate. |
| **USD / session** | Set a separate SDK budget per connection. At $10 each, a parent and two children can spend about $30 combined. Reconnecting starts new budgets. |
| **Interrupt** | Interrupt the selected session, pause the timer and clear queued messages. Other active sessions may continue. |
| **Disconnect** | Stop the whole group. |

<details>
<summary><strong>Link named sessions or separate worktrees</strong></summary>

Choose **Link manually** before connecting and enter one line per child.

```text
review|new
tests|new|/absolute/path/to/worktree
```

Replace `new` with an existing session UUID to resume it. The app saves assigned IDs for future connections. Choose **Off** to disable the relay.

The parent uses `mcp__relay__roster` and `mcp__relay__message`. Each delegated reply can trigger a new billable parent turn with the last 10,000 characters of the report. A user or timer prompt renews an allowance of 12 delegations. Each recipient queues up to 12 messages.

</details>

## Permissions and troubleshooting

- **Tool approvals.** The relay is allowed. The SDK denies other tools that need approval by default. **Auto-approve tool calls** enables bypass permissions across the group and can allow commands, deletions and deployments without confirmation. Review project settings, hooks and MCP servers first.
- **Credentials.** The app stores preferences and the wake prompt in `~/.config/claude-coding-agent/settings.json`. Keep secrets out of prompts. Optional key storage uses KWallet or Secret Service. **Forget** removes the saved key. It cannot clear a shell variable.
- **Model access error.** Check the key, organization, workspace and model against a working client. With an environment key, the app inherits the shell’s API endpoint and custom headers. A pasted or keyring key uses the standard Anthropic endpoint without inherited custom headers. The app does not switch models on failure.
- **Connection loss.** Errors pause automation. Idle connections can retry twice with the remaining budget. Check what completed before resending an interrupted turn.

## Local checks

Run these after setup. The integration test uses dummy credentials, an isolated home directory and a loopback API.

```bash
.venv/bin/python -m unittest -v
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software ./run.sh --check-ui
.venv/bin/python smoke.py
```

Independent project built with Python, Qt Quick and the Claude Agent SDK. This project is unaffiliated with Anthropic.
