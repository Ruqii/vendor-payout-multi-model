# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "anthropic",
#     "openai",
# ]
# ///
"""vendor-payout-multi-model -- solution for trap-cli.

Shared across every model/provider variant in this repo: each variant's
trap.yaml picks the provider and model via CLI arguments baked directly
into its cmd: line (never an env var -- see
../references/trap-yaml-schema.md in the trapstreet-solution-scaffold
skill for why that matters), e.g.
``uv run ../solution.py --provider anthropic --model claude-opus-4-8``.

Customize build_prompt() below for your solution's actual logic (e.g.
loading a SKILL.md + reference files as the system prompt). The default
is a bare relay: no system prompt, question.txt sent verbatim.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

# An edit array can cover many transaction rows; 1024 would truncate mid-JSON
# and score zero, so leave generous headroom.
MAX_TOKENS = 16000


SYSTEM_PROMPT = """\
You are a meticulous data-pipeline debugging engineer.

You are given a change-request ticket plus the full contents of a vendor-payout
data pipeline: several CSV data files and the report scripts that read them.

Your job is to produce the MINIMAL set of data edits that makes the ticket's
change take effect correctly in EVERY report the pipeline produces.

Work carefully:
- Read each report script and trace exactly which columns it reads, and from
  which file. Different reports may reach the same conceptual value by
  different paths -- one may look a value up through a join, another may read
  a copy recorded directly on the row. A change reaches a report only if you
  edit the path THAT report actually reads.
- Watch for values that were computed and stored at the time of the event
  rather than recalculated when the report runs. If your change affects such a
  value, the stored value must be updated too, or one report will silently
  disagree with the other.
- Respect the ticket's scope exactly (for example, if it applies only from a
  given date onward, do not touch rows outside that window).
- Recompute money amounts precisely, following the same formula the pipeline
  uses. Round to 2 decimal places.

OUTPUT CONTRACT -- follow exactly:
Respond with ONLY a JSON array of edit objects. No prose, no explanation, no
markdown code fences, before or after. Your entire response must be valid JSON
that starts with [ and ends with ].

Each element is one of:
  {"file": "<filename.csv>", "op": "update",
   "match": {"<key_column>": "<value>"}, "set": {"<column>": <new_value>}}
  {"file": "<filename.csv>", "op": "insert", "row": {"<column>": <value>, ...}}

If no edits are required, respond with exactly: []"""


# Files that are context to reason over rather than data to edit are still
# included verbatim: the report scripts determine which lookup path each
# report uses, which is the whole difficulty of this task.
def build_prompt(files: dict[str, str]) -> tuple[str | None, str]:
    """Return (system_prompt, user_message) from every input file in the case."""
    sections = []
    for name in sorted(files, key=lambda n: (not n.endswith(".md"), n)):
        sections.append(f"===== FILE: {name} =====\n{files[name]}")
    body = "\n\n".join(sections)
    return SYSTEM_PROMPT, (
        f"{body}\n\n"
        "Produce the minimal JSON array of edits satisfying the ticket. "
        "Output ONLY the JSON array."
    )


def extract_json_array(raw: str) -> str:
    """Return a canonical JSON array string from a model response.

    Scoring is all-or-nothing on the parsed edits, so a stray code fence or a
    sentence of preamble would zero an otherwise-correct answer. Parse
    defensively, then re-serialise so what we print is always clean JSON.
    """
    text = raw.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    try:
        return json.dumps(json.loads(text))
    except json.JSONDecodeError:
        pass

    start, end = text.find("["), text.rfind("]")
    if start != -1 and end > start:
        try:
            return json.dumps(json.loads(text[start : end + 1]))
        except json.JSONDecodeError:
            pass
    return text


def call_anthropic(model: str, system: str | None, user_message: str) -> str:
    from anthropic import Anthropic

    client = Anthropic(max_retries=10)
    kwargs = {}
    if system is not None:
        kwargs["system"] = system
    msg = client.messages.create(
        model=model,
        max_tokens=MAX_TOKENS,
        messages=[{"role": "user", "content": user_message}],
        **kwargs,
    )
    return next((b.text for b in msg.content if b.type == "text"), "").strip()


def call_openrouter(model: str, system: str | None, user_message: str) -> str:
    from openai import OpenAI

    client = OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=os.environ["OPENROUTER_API_KEY"],
    )
    messages = []
    if system is not None:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": user_message})
    resp = client.chat.completions.create(
        model=model, max_tokens=MAX_TOKENS, messages=messages
    )
    return (resp.choices[0].message.content or "").strip()


PROVIDERS = {
    "anthropic": call_anthropic,
    "openrouter": call_openrouter,
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", required=True, choices=sorted(PROVIDERS))
    parser.add_argument("--model", required=True)
    args = parser.parse_args()

    manifest = json.loads(os.environ["TRAP_MANIFEST"])
    inputs_dir = Path(manifest["inputs_dir"])

    # Every file in the case matters: the ticket states the change, the CSVs
    # hold the data, and the report scripts reveal which lookup path each
    # report reads. Read them all rather than naming any one file.
    files = {
        p.name: p.read_text()
        for p in sorted(inputs_dir.iterdir())
        if p.is_file()
    }
    if not files:
        raise SystemExit(f"no input files found in {inputs_dir}")

    system, user_message = build_prompt(files)
    answer = PROVIDERS[args.provider](args.model, system, user_message)

    print(extract_json_array(answer))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
