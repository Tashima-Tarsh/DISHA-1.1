# Public cricket, AWS IAM administration

Public match data, model readiness, fixture discovery, and stateless research use authentication type NONE with the existing API Gateway throttle. The website does not require Cognito sign-in.

Saved private records, workspaces, uploaded contest fields and private reconciliation require an AWS IAM-authorized request on the direct REST API, not a CloudFront-rewritten URL. Sign using your existing AWS SDK credential provider chain (e.g. SageMaker role or AWS SSO profile). Do not place AWS access keys in frontend JavaScript or a browser. The model admin base URL is https://74iot0ejmj.execute-api.ap-southeast-2.amazonaws.com/app-v1/private/ .

The Lambda derives ownership from the verified same-account API Gateway identity and immutable IAM user or role principal ID. Different sessions of the same role share that private admin workspace. Different principals receive different namespaces. Cross-account, anonymous, root, malformed or client-supplied owners are rejected. IAM authorization permissions continue to be enforced by API Gateway. No permissions are granted to the public.

Existing Cognito-owned records remain intact under their original owner IDs. They are not automatically disclosed, reassigned or deleted. Any historical private-record migration requires a separately verified old-owner-to-IAM-principal mapping.

Once the IAM-capable GitHub commit has deployed to the production alias, use the existing signed AWS administration session to review and apply the cutover:

    python infra/aws/configure_iam_admin.py --history-api 4n8k6xdumc --model-api 74iot0ejmj --revision FULL_DEPLOYED_SHA
    python infra/aws/configure_iam_admin.py --history-api 4n8k6xdumc --model-api 74iot0ejmj --revision FULL_DEPLOYED_SHA --apply

The cutover checks that the alias is pinned to the given commit, keeps the model integration on prod, and reads exported public/IAM authorizations back from both API stages. A direct API Gateway SigV4 request is required for private access. No Cognito resource deletion is necessary for this transition.
