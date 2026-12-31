import json
import subprocess
from pathlib import Path

import aws_cdk as core
import aws_cdk.assertions as assertions

from shortlink.shortlink_stack import ShortlinkStack

ROOT = Path(__file__).resolve().parents[2]
ARTICLE_URL = "https://www.hakt.tech/blog/build-your-own-url-shortener"
SITE_URL = "https://www.hakt.tech"


def synth_template():
    app = core.App()
    stack = ShortlinkStack(app, "ShortlinkStack")
    return assertions.Template.from_stack(stack)


def injected_function_code():
    cloudfront_path = ROOT / "shortlink/cloudfront"
    landing_page = json.dumps((cloudfront_path / "landing.html").read_text())
    function_code = (cloudfront_path / "reject_bare_path.js").read_text()
    return function_code.replace("__LANDING_HTML__", landing_page)


def run_viewer_request(method, uri):
    script = (
        injected_function_code()
        + "\nconst result = handler({ request: { method: "
        + json.dumps(method)
        + ", uri: "
        + json.dumps(uri)
        + " } })\n"
        + "console.log(JSON.stringify(result))\n"
    )
    completed = subprocess.run(
        ["node", "-e", script],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(completed.stdout)


def test_routes():
    template = synth_template()
    template.has_resource_properties("AWS::ApiGatewayV2::Route", {
        "RouteKey": "GET /{token}",
        "AuthorizationType": "CUSTOM"
    })

    template.has_resource_properties("AWS::ApiGatewayV2::Route", {
        "RouteKey": "POST /",
        "AuthorizationType": "AWS_IAM"
    })

    template.resource_properties_count_is("AWS::ApiGatewayV2::Route", {
        "RouteKey": "GET /",
    }, 0)


def test_distribution():
    template = synth_template()
    template.has_resource_properties("AWS::CloudFront::Distribution", {
        "DistributionConfig": {
            "Aliases": assertions.Match.array_with(["shortlink.hakt.tech"]),
            "DefaultCacheBehavior": {
                "OriginRequestPolicyId": core.aws_cloudfront.OriginRequestPolicy.ALL_VIEWER.origin_request_policy_id
            }
        },
    })


def test_cloudfront_function_inlines_landing_page():
    template = synth_template()
    functions = template.find_resources("AWS::CloudFront::Function")
    assert functions
    function_code = next(iter(functions.values()))["Properties"]["FunctionCode"]
    assert ARTICLE_URL in function_code
    assert SITE_URL in function_code
    assert "Zackary Frazier's URL shortener" in function_code
    assert "__LANDING_HTML__" not in function_code
    assert "<form" not in function_code.lower()


def test_root_path_returns_landing_page():
    result = run_viewer_request("GET", "/")
    assert result["statusCode"] == 200
    assert result["headers"]["content-type"]["value"] == "text/html; charset=utf-8"
    assert "Zackary Frazier's URL shortener" in result["body"]
    assert ARTICLE_URL in result["body"]
    assert SITE_URL in result["body"]
    assert "<form" not in result["body"].lower()


def test_non_token_paths_return_landing_page():
    for uri in ("/not-a-token", "/favicon.ico", "/foo/bar", "/abc12"):
        result = run_viewer_request("GET", uri)
        assert result["statusCode"] == 404
        assert ARTICLE_URL in result["body"]
        assert SITE_URL in result["body"]
        assert "Zackary Frazier's URL shortener" in result["body"]


def test_token_paths_are_forwarded():
    result = run_viewer_request("GET", "/aB3xY9")
    assert result["uri"] == "/aB3xY9"
    assert result["method"] == "GET"
    assert "statusCode" not in result


def test_post_is_forwarded():
    result = run_viewer_request("POST", "/")
    assert result["uri"] == "/"
    assert result["method"] == "POST"
    assert "statusCode" not in result
