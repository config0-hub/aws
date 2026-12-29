# AWS authoring assets

`config0/assets/_workflows/` holds the `run.py` files that declare work. Each
Terraform workflow names its execgroup and passes the deployment to `tf_executor`.

For workflow arguments, see the workflow's `_docs/README.md` where available. For
Terraform inputs and outputs, see the corresponding execgroup under
`config0/assets/_execgroups/`. Workflow defaults can differ from module defaults.
The scripts used by AWS orders live in `config0/assets/_scripts/`.
