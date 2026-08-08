# vendor-payout-multi-model

Three models, one debugging task: [**debug-vendor-payout-pipeline**](https://trapstreet.run/tasks/debug-vendor-payout-pipeline)
on [trapstreet.run](https://trapstreet.run).

The task hands the solution a vendor-consignment payout pipeline whose reports disagree, and
asks it to produce correct ones. Four cases, deliberately few and hard.

| Model | Score | Directory |
|---|---|---|
| `claude-opus-5` | **1.00** | [`claude-opus-5/`](./claude-opus-5) |
| `claude-sonnet-5` | 0.75 | [`claude-sonnet-5/`](./claude-sonnet-5) |
| `openai/gpt-5.6-luna-pro` | 0.75 | [`gpt-5.6-luna-pro/`](./gpt-5.6-luna-pro) |

Same prompt, same cases, same judge — only the model differs.
[See the board →](https://trapstreet.run/tasks/debug-vendor-payout-pipeline)

## Reproducing

```bash
uv tool install trap-cli
tp run --task debug-vendor-payout-pipeline    # from one of the model directories
```

Each directory holds its own `trap.yaml` pinned to the task's registered commit, so a re-run
gets the same cases and the same judge. Set the provider key in `.env` — see
[`.env.example`](./.env.example).

Built with [`trapstreet-solution-scaffold`](https://github.com/trapstreet/trapstreet-skills).
