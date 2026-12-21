# The old publish script (historical, described only)

During the 3 to 5 Dec build the crew pushed to GitHub with a small shell script kept outside the repo. It is not in this repo and is not needed by one builder who pushes directly. What it did, in order:

1. Refused to run while a merge was in progress (exit 2).
2. Fetched the remote branch `engine` and refused if it had moved since the last publish (exit 3).
3. Ran a name scan of the tip of `engine` against a private pattern file (exit 4 on a hit; the file is not in the repo and its contents are not reproduced here).
4. Ran a secret scan for key-shaped strings in the tip (exit 5 on a hit).
5. Took the tree of the local `engine` tip, committed it as one clean snapshot (default message `Sync engine <short sha>`) on top of a local `publish/engine` branch, and pushed that commit to the remote branch `engine`. The token came from the environment only.

Effect: the multi-seat history of the local branch never left the box; GitHub shows one snapshot commit per push. A single builder can keep the same safety by running a name scan and a secret scan before every push (`scripts/name_scan.sh` exists in the repo) and never pushing a token.
