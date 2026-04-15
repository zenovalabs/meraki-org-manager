from __future__ import annotations

import argparse
import json
from pathlib import Path

from meraki_org_manager.gateway import MerakiDashboardGateway
from meraki_org_manager.logging_utils import configure_logging
from meraki_org_manager.repository import ConfigRepository
from meraki_org_manager.services.deployment import DeploymentService
from meraki_org_manager.settings import AppSettings
from meraki_org_manager.web import create_app


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Meraki organization and network onboarding utility.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    deploy_parser = subparsers.add_parser("deploy", help="Deploy one saved organization configuration.")
    deploy_parser.add_argument("--org-name", required=True, help="Organization name stored in config.")
    deploy_parser.add_argument(
        "--config",
        default="config/organizations.yaml",
        help="Path to the YAML configuration file.",
    )

    serve_parser = subparsers.add_parser("serve", help="Run the local web interface.")
    serve_parser.add_argument("--host", help="Host override for the web server.")
    serve_parser.add_argument("--port", type=int, help="Port override for the web server.")
    serve_parser.add_argument(
        "--config",
        default="config/organizations.yaml",
        help="Path to the YAML configuration file.",
    )

    list_parser = subparsers.add_parser("list-configs", help="List saved organization configurations.")
    list_parser.add_argument(
        "--config",
        default="config/organizations.yaml",
        help="Path to the YAML configuration file.",
    )

    show_parser = subparsers.add_parser("show-config", help="Print one organization configuration as JSON.")
    show_parser.add_argument("--org-name", required=True, help="Organization name stored in config.")
    show_parser.add_argument(
        "--config",
        default="config/organizations.yaml",
        help="Path to the YAML configuration file.",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    settings = AppSettings.from_env()
    logger = configure_logging(settings.log_path, settings.log_level)

    if args.command == "deploy":
        repository = ConfigRepository(Path(args.config))
        deployment = repository.get_by_org_name(args.org_name)
        if deployment is None:
            parser.error(f"Organization '{args.org_name}' not found in {args.config}.")
        gateway = MerakiDashboardGateway(settings)
        service = DeploymentService(gateway, logger=logger)
        result = service.deploy(deployment)
        repository.upsert(result.deployment, original_org_name=args.org_name)
        print(json.dumps(result.model_dump(mode="json"), indent=2))
        return 0

    if args.command == "serve":
        import uvicorn

        app = create_app(config_path=Path(args.config), settings=settings)
        uvicorn.run(
            app,
            host=args.host or settings.web_host,
            port=args.port or settings.web_port,
        )
        return 0

    if args.command == "list-configs":
        repository = ConfigRepository(Path(args.config))
        for name in repository.list_organization_names():
            print(name)
        return 0

    if args.command == "show-config":
        repository = ConfigRepository(Path(args.config))
        deployment = repository.get_by_org_name(args.org_name)
        if deployment is None:
            parser.error(f"Organization '{args.org_name}' not found in {args.config}.")
        print(deployment.model_dump_json(indent=2))
        return 0

    return 1
