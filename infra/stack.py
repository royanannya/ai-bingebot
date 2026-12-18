import json
import os
from pathlib import Path

import aws_cdk as cdk
from aws_cdk import aws_apigateway as apigw
from aws_cdk import aws_dynamodb as ddb
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as _lambda
from constructs import Construct

ROOT = Path(__file__).resolve().parent.parent


class BingeBotStack(cdk.Stack):
    def __init__(self, scope: Construct, id: str, **kwargs):
        super().__init__(scope, id, **kwargs)

        env = {"BINGEBOT_MODEL_ID": "us.amazon.nova-lite-v1:0"}
        # Live TMDB search in the API. Read from your shell at deploy time, never stored in the repo.
        # It is visible to anyone who can read the Lambda's configuration in your account.
        if os.environ.get("TMDB_API_KEY"):
            env["TMDB_API_KEY"] = os.environ["TMDB_API_KEY"]
        gr_file = ROOT / "data" / "guardrail.json"
        if gr_file.exists():  # created in level 7
            gr = json.loads(gr_file.read_text())
            env["BINGEBOT_GUARDRAIL_ID"] = gr["id"]
            env["BINGEBOT_GUARDRAIL_VERSION"] = gr["version"]

        # Usage counters and the temporary dashboard passcode. Counts only, never viewer text.
        table = ddb.Table(
            self, "StatsTable",
            partition_key=ddb.Attribute(name="pk", type=ddb.AttributeType.STRING),
            sort_key=ddb.Attribute(name="sk", type=ddb.AttributeType.STRING),
            billing_mode=ddb.BillingMode.PAY_PER_REQUEST,
            time_to_live_attribute="ttl",
            removal_policy=cdk.RemovalPolicy.DESTROY,
        )
        env["BINGEBOT_TABLE"] = table.table_name

        fn = _lambda.Function(
            self, "ApiFunction",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="backend.handler.handler",
            code=_lambda.Code.from_asset(str(ROOT), exclude=["*", "!bingebot", "!bingebot/**", "!backend", "!backend/**",
                                                            "!data", "!data/**", "data/guardrail.json", "**/__pycache__"]),
            timeout=cdk.Duration.seconds(29),  # API Gateway's own limit is 29 s
            memory_size=512,
            environment=env,
        )
        table.grant_read_write_data(fn)
        # Workshop-wide resource scope: Nova uses cross-region inference profiles, which span several ARNs.
        fn.add_to_role_policy(iam.PolicyStatement(
            actions=["bedrock:InvokeModel", "bedrock:ApplyGuardrail"], resources=["*"]))

        api = apigw.LambdaRestApi(
            self, "Api", handler=fn, proxy=True,
            default_cors_preflight_options=apigw.CorsOptions(
                allow_origins=apigw.Cors.ALL_ORIGINS, allow_methods=["GET", "POST", "OPTIONS"]),
            deploy_options=apigw.StageOptions(
                stage_name="prod",
                # A whole room shares one stack: cap the spend and protect Bedrock quotas.
                throttling_rate_limit=20, throttling_burst_limit=40),
        )
        cdk.CfnOutput(self, "ApiUrl", value=api.url)
        cdk.CfnOutput(self, "StatsTableName", value=table.table_name)
