# Hugging Face copy: how it works and how to set it up

`huggingface.co/datasets/qvsc-bench/qvsc` is a read-only copy of this repository's data. GitHub
remains the source of truth: submissions arrive as pull requests here, and the copy follows.

## What happens on every merge

1. `validate submissions` (`.github/workflows/validate.yml`) runs on the push to `main`.
2. If it passes, `sync to Hugging Face` (`.github/workflows/hf-sync.yml`) starts, runs
   `python -m qvsc.hf_export --out build/hf` and uploads the folder with `huggingface_hub`.
   The upload mirrors the folder exactly (files deleted here are deleted there) and makes no commit
   when nothing changed. The Hub commit message names the GitHub commit.

`qvsc/hf_export.py` documents what is copied and the checks it runs first. In short: the instances,
indexes, submissions and leaderboard data of MIS, Max-Cut and LABS; for K-SAT only the index, the
reference results and the submissions, because the formulas stay with their publishers; never the
planted-instance secret, which is not in this repository, and never a file whose hash is listed as
a hidden planted solution in `problems/maxcut/instances/planted.csv`. The dataset card is
`hf/README.md` (a template: `$name` fields are filled in at build time) and the licence summary is
`hf/LICENSES.md`.

To see exactly what would be uploaded, without any network access:

```bash
python -m qvsc.hf_export --out build/hf
```

## One-time setup (maintainer account needed)

1. Create the organisation `qvsc-bench` on Hugging Face: https://huggingface.co/organizations/new
2. Create the dataset `qvsc-bench/qvsc` (public): https://huggingface.co/new-dataset
3. Create a fine-grained access token: https://huggingface.co/settings/tokens/new?tokenType=fineGrained
   with write access to the repositories of the `qvsc-bench` organisation only.
4. Add it to this repository as the Actions secret `HF_TOKEN`:
   https://github.com/qvsc-bench/qvsc/settings/secrets/actions/new
5. Run the workflow once by hand: https://github.com/qvsc-bench/qvsc/actions/workflows/hf-sync.yml
   ("Run workflow"). Later merges sync automatically.

Without the secret, the workflow still builds the folder and reports that nothing was uploaded.
If the token is ever exposed, revoke it on the tokens page and replace the secret.
