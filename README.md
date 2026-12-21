# AWS authoring assets

`stacks/_config0_configs/` holds the `run.py` files that declare work. Each
Terraform stack names its execgroup and passes the deployment to `tf_executor`.

For stack arguments, see the stack's `_docs/README.md` where available. For
Terraform inputs and outputs, see the corresponding execgroup under
`execgroups/_config0_configs/`. Stack defaults can differ from module defaults.
The scripts used by AWS orders live in `scripts/_config0_configs/_bin/`.
