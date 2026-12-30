"""
Copyright (C) 2025 Gary Leong <gary@config0.com>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program.  If not, see <https://www.gnu.org/licenses/>.
"""

from textwrap import indent

import yaml

from config0_publisher.terraform import TFConstructor


class _BuildSpecs:
    """Assemble the buildspec when the caller supplies no complete template."""

    def __init__(self, workflow):
        self.workflow = workflow
        self._init_buildspecs()

    def _init_buildspecs(self):
        # The *_hash buildspec parts are optional: unset means the default.
        if self.workflow.get_attr("ssm_params_hash"):
            self.ssm_params = self.workflow.b64_decode(self.workflow.ssm_params_hash)
        else:
            self.ssm_params = {}

        if self.workflow.get_attr("prebuild_hash"):
            self.prebuild = self.workflow.b64_decode(self.workflow.prebuild_hash)
        else:
            self.prebuild = self._default_prebuild()

        if self.workflow.get_attr("build_hash"):
            self.build = self.workflow.b64_decode(self.workflow.build_hash)
        elif self.workflow.get_attr("docker_registry") == "ecr":
            self.build = self._default_docker_ecr()
        elif self.workflow.get_attr("docker_registry") == "dockerhub":
            self.build = self._default_dockerhub()

        if self.workflow.get_attr("postbuild_hash"):
            self.postbuild = self.workflow.b64_decode(self.workflow.postbuild_hash)
        else:
            self.postbuild = self._default_postbuild()

    def _add_build_lines(self, lines):
        self.contents += indent(yaml.safe_dump(lines, width=float("inf")), " " * 7)

    def _default_base(self):
        self.contents = '''
version: 0.2
env:
  variables:
    code_dir: /tmp/code/src
    AWS_DEFAULT_REGION: ${aws_default_region}
    AWS_ACCOUNT_ID: ${aws_account_id}
    S3_BUCKET: ${s3_bucket}
'''
        # Always emit phases, even when the build reads no SSM parameters.
        if self.ssm_params:
            self.contents = self.contents + ' ' * 2 + 'parameter-store:'
            self.contents = self.contents + "\n"

            for key, value in self.ssm_params.items():
                self.contents = self.contents + ' ' * 4 + f'{key}: {value}'
                self.contents = self.contents + "\n"

        self.contents = self.contents + 'phases:'

    @staticmethod
    def _default_prebuild_headers():
        contents = '''
  pre_build:
    on-failure: CONTINUE
    commands:
'''
        return contents

    def _default_prebuild(self):
        lines = []

        if self.ssm_params.get("DOCKER_TOKEN") and self.workflow.get_attr("docker_registry") == "dockerhub":
            lines.append(
                'echo $DOCKER_TOKEN | docker login --username $DOCKER_USERNAME --password-stdin')

        if self.workflow.get_attr("docker_registry") == "ecr":
            lines.append('aws ecr get-login-password --region $AWS_DEFAULT_REGION | docker login --username AWS --password-stdin $AWS_ACCOUNT_ID.dkr.ecr.$AWS_DEFAULT_REGION.amazonaws.com')

        # The execgroup replaces named placeholders, not shell expressions.
        # A second dollar sign would expand to the shell PID and corrupt COMMIT_HASH.
        lines.append(
            'export COMMIT_HASH=${COMMIT_HASH:=$CODEBUILD_RESOLVED_SOURCE_VERSION}')
        lines.append('mkdir -p ~/.ssh')
        # SSH_KEY is the parameter-store value of /ec2/keypair/<key_pair_id>:
        # the PEM as EC2 stored it, not base64.
        lines.append('printf \'%s\\n\' "$SSH_KEY" > ~/.ssh/id_rsa')
        lines.append('chmod 600 ~/.ssh/id_rsa')
        lines.append('eval "$(ssh-agent -s)"')
        lines.append('mkdir -p $code_dir')
        lines.append('cd $code_dir')
        lines.append('git init')
        lines.append('git remote add origin $GIT_URL')
        lines.append('git fetch --quiet origin ')
        lines.append('git checkout --quiet -f $COMMIT_HASH')
        lines.append('rm -rf .git')

        return lines

    @staticmethod
    def _default_build_headers():
        contents = '''
  build:
    commands:
'''
        return contents

    @staticmethod
    def _default_dockerhub():
        lines = ['docker build -t docker.io/$DOCKER_USERNAME/$DOCKER_REPO_NAME:$COMMIT_HASH . -f Dockerfile',
                 'docker tag docker.io/$DOCKER_USERNAME/$DOCKER_REPO_NAME:$COMMIT_HASH docker.io/$DOCKER_USERNAME/$DOCKER_REPO_NAME:latest',
                 'docker push docker.io/$DOCKER_USERNAME/$DOCKER_REPO_NAME --all-tags']

        return lines

    @staticmethod
    def _default_docker_ecr():
        lines = [
            'docker build -t $AWS_ACCOUNT_ID.dkr.ecr.$AWS_DEFAULT_REGION.amazonaws.com/$DOCKER_REPO_NAME:$COMMIT_HASH . -f Dockerfile',
            'docker tag $AWS_ACCOUNT_ID.dkr.ecr.$AWS_DEFAULT_REGION.amazonaws.com/$DOCKER_REPO_NAME:$COMMIT_HASH $AWS_ACCOUNT_ID.dkr.ecr.$AWS_DEFAULT_REGION.amazonaws.com/$DOCKER_REPO_NAME:latest',
            'docker push $AWS_ACCOUNT_ID.dkr.ecr.$AWS_DEFAULT_REGION.amazonaws.com/$DOCKER_REPO_NAME --all-tags']

        return lines

    @staticmethod
    def _default_postbuild_headers():
        contents = '''
  post_build:
    commands:
'''
        return contents

    @staticmethod
    def _default_postbuild():
        lines = [
            'echo "export CODEBUILD_BUILD_ARN=$CODEBUILD_BUILD_ARN" > /tmp/codebuild.env ; echo "export CODEBUILD_BUILD_ID=$CODEBUILD_BUILD_ID" >> /tmp/codebuild.env ; echo "export CODEBUILD_BUILD_NUMBER=$CODEBUILD_BUILD_NUMBER" >> /tmp/codebuild.env',
            'echo "" ; cat /tmp/codebuild.env ; echo ""']

        return lines

    def _insert_prebuild(self):
        self.contents = self.contents + self._default_prebuild_headers()
        return self._add_build_lines(self.prebuild)

    def _insert_build(self):
        self.contents = self.contents + self._default_build_headers()
        return self._add_build_lines(self.build)

    def _insert_postbuild(self):
        self.contents = self.contents + self._default_postbuild_headers()
        return self._add_build_lines(self.postbuild)

    def get(self):
        self._default_base()
        self._insert_prebuild()
        self._insert_build()
        self._insert_postbuild()

        return self.contents


def run(wf):
    """Declare the CodeBuild project and pass its encoded buildspec to Terraform."""
    wf.required("s3_bucket", tags="tfvar,db", types="str")
    wf.required("s3_bucket_output", tags="tfvar,db", types="str")
    codebuild_name = wf.required("codebuild_name", tags="tfvar,db", types="str")
    wf.optional("image_type", default='LINUX_CONTAINER', tags="tfvar,db", types="str")
    wf.optional("build_image", default='aws/codebuild/standard:8.0', tags="tfvar,db", types="str")
    wf.optional("build_timeout", default='444', tags="tfvar", types="str")
    wf.optional("compute_type", default='BUILD_GENERAL1_SMALL', tags="tfvar,db", types="str")
    wf.optional("privileged_mode", default=True, tags="tfvar", types="bool")
    codebuild_env_vars_hash = wf.optional("codebuild_env_vars_hash", tags="tfvar", types="str")
    wf.optional("description", tags="tfvar", types="str")
    wf.optional("buildspec_hash", tags="tfvar", types="str")
    wf.optional("prebuild_hash", types="str")
    wf.optional("build_hash", types="str")
    wf.optional("postbuild_hash", types="str")
    wf.optional("ssm_params_hash", types="str")
    wf.optional("docker_registry", choices=["ecr", "dockerhub"], default="ecr", types="str")
    aws_default_region = wf.optional("aws_default_region",
                                     default="eu-west-1",
                                     tags="tfvar,resource,db,tf_exec_env",
                                     types="str")

    # Terraform configures the VPC only when all three inputs are present.
    # Use None for missing IDs because the string "null" is truthy.
    subnet_ids = wf.optional("subnet_ids", default=None)
    wf.optional("vpc_id", default=None, tags="tfvar,db", types="str")
    security_group_id = wf.optional("security_group_id", default=None, tags="db", types="str")

    wf.add_execgroup("config0-hub:::aws::codebuild", "tf_execgroup")

    wf.add_subworkflow('config0-hub:::config0_core::tf_executor')

    if not wf.get_attr("buildspec_hash"):
        _buildspec = _BuildSpecs(wf)
        wf.set_variable("buildspec_hash",
                        wf.b64_encode(_buildspec.get()),
                        tags="tfvar",
                        types="str")

    if wf.get_attr("subnet_ids"):
        wf.set_variable("subnet_ids",
                        sorted(wf.to_list(subnet_ids)),
                        tags="tfvar",
                        types="list")

    if wf.get_attr("security_group_id"):
        wf.set_variable("security_group_ids",
                        [security_group_id],
                        tags="tfvar",
                        types="list")

    if wf.get_attr("codebuild_env_vars_hash"):
        wf.set_variable("codebuild_env_vars",
                        wf.b64_decode(codebuild_env_vars_hash),
                        tags="tfvar",
                        types="dict")

    if not wf.get_attr("description"):
        wf.set_variable("description",
                        f"Codebuild project {codebuild_name}",
                        tags="tfvar",
                        types="str")

    wf.vars.timeout = 1800

    # The cloudposse/codebuild/aws module requires OpenTofu 1.3 or later.
    tf = TFConstructor(workflow=wf,
                       provider="aws",
                       execgroup_name=wf.execgroups.tf_execgroup.name,
                       resource_name=codebuild_name,
                       resource_type="aws_codebuild",
                       tf_runtime="tofu:1.13.11")

    tf.include(values={
        "aws_default_region": aws_default_region,
        "name": codebuild_name,
        "codebuild_project_name": codebuild_name
    })

    tf.output(keys=["service_role",
                    "environment",
                    "arn",
                    "project_name"])

    wf.workflows.tf_executor.insert(display=True, **tf.get())
