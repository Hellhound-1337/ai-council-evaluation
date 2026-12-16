# AI Council Evaluation

If two reviewers quote the same report, how many sources do we have? One. This tool traces the quotation back to its source before counting agreement.

## Try the local example

From the repository root, use Python 3.12 and its standard library.

```sh
python3.12 -B operator_workspace.py --port 0
```

Open the local URL printed in the terminal. Open the fictional role-packet review. Compare a supported answer with an unresolved conflict. Check the quotation, the source it came from and which other records depend on it. The workspace replays recorded responses offline. Stop the server with Ctrl+C.

## What the comparison shows

A separate hosted comparison gave the council and a single reader of the full evidence 7/7 each. The council retained three supported answers and withheld both conflicts. The trial was too small to establish an advantage. Giving the baseline only one source would have confounded access with judgment.

## Command-line check

```sh
python3.12 -B operator_workspace.py verify-audit --help
```

The verifier expects a local packet and an audit file. Help shows the argument order without running an evaluation.

[Entry point](operator_workspace.py) · [Private case study](https://app.notion.com/p/43298b9d1809810da87ec48b4a8fb414)

## Sources and redistribution

Private review snapshot; no public distribution license is granted here.
