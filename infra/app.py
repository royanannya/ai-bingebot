import aws_cdk as cdk

from stack import BingeBotStack

app = cdk.App()
BingeBotStack(app, "BingeBotStack")
app.synth()
