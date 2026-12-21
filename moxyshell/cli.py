import argparse
import sys

from moxyshell.core.shell import MoxyShell
from moxyshell.core.session import ShellSession
from moxyshell.services import ai_gateway, native, ai_profiles, doctor
from moxyshell.ui.banner import StartupBanner
from moxyshell.ui.terminal import TerminalRenderer


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="moxyshell", description="MOXYSHELL virtual and native terminal"
    )
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--virtual", action="store_true", help="start the virtual shell (default)")
    modes.add_argument("--native", action="store_true", help="explicitly start a real OS shell")
    commands = parser.add_subparsers(dest="command")
    ai = commands.add_parser("ai", help="ask an explicitly selected AI endpoint (text only)")
    ai.add_argument("--model")
    ai.add_argument("--profile", help="explicitly select a saved AI profile")
    ai.add_argument("--base-url")
    ai.add_argument("--api-key-env", help="name of environment variable to use for authorization")
    ai.add_argument("--timeout", type=float, default=30)
    ai.add_argument("--max-tokens", type=int, default=ai_gateway.DEFAULT_MAX_TOKENS,
                    help="requested output token limit (1–8192; default 2048)")
    ai.add_argument("prompt")
    models = commands.add_parser("ai-models", help="list models from a selected AI endpoint")
    models.add_argument("--base-url")
    models.add_argument("--profile", help="explicitly select a saved AI profile")
    models.add_argument("--api-key-env", help="name of environment variable to use for authorization")
    models.add_argument("--timeout", type=float, default=30)
    profiles = commands.add_parser("ai-profile", help="manage local AI endpoint profiles")
    profile_commands = profiles.add_subparsers(dest="profile_action", required=True)
    add = profile_commands.add_parser("add", help="save a new profile (never overwrites)")
    add.add_argument("name")
    add.add_argument("--model", required=True)
    add.add_argument("--base-url", default=ai_gateway.DEFAULT_BASE_URL)
    add.add_argument("--api-key-env", help="environment variable NAME, not a key")
    profile_commands.add_parser("list")
    profile_commands.add_parser("show").add_argument("name")
    profile_commands.add_parser("remove").add_argument("name")
    commands.add_parser("doctor", help="show offline host and process diagnostics")
    args = parser.parse_args(argv)

    if args.command and (args.virtual or args.native):
        parser.error("Use subcommands without a shell mode flag")

    if args.command == "doctor":
        print(doctor.report())
        return 0

    if args.command == "ai-profile":
        try:
            store = ai_profiles.ProfileStore()
            if args.profile_action == "add":
                store.add(args.name, ai_profiles.AIProfile(args.model, args.base_url, args.api_key_env))
                print("AI profile saved.")
            elif args.profile_action == "list":
                print("\n".join(store.names()))
            elif args.profile_action == "show":
                profile = store.get(args.name)
                print(f"Model: {profile.model}\nEndpoint: {profile.base_url}\n"
                      f"API key environment variable: {profile.api_key_env or '(none)'}")
            else:
                store.remove(args.name)
                print("AI profile removed.")
            return 0
        except ai_gateway.AIError as error:
            print(f"AI profile error: {error}", file=sys.stderr)
            return 1

    if args.command in ("ai", "ai-models"):
        if args.profile is not None and (args.base_url is not None or args.api_key_env is not None
                                         or getattr(args, "model", None) is not None):
            parser.error("--profile cannot be combined with --model, --base-url or --api-key-env")
        if args.command == "ai" and args.profile is None and args.model is None:
            parser.error("ai requires --model or --profile")
        try:
            profile = ai_profiles.ProfileStore().get(args.profile) if args.profile is not None else None
            options = dict(
                base_url=profile.base_url if profile else (args.base_url if args.base_url is not None else ai_gateway.DEFAULT_BASE_URL),
                api_key_env=profile.api_key_env if profile else args.api_key_env,
                timeout=args.timeout,
            )
            if args.command == "ai-models":
                names = ai_gateway.list_models(**options)
                if names:
                    print("\n".join(names))
                else:
                    print("No models advertised by the endpoint.", file=sys.stderr)
            else:
                result = ai_gateway.chat_response(
                    profile.model if profile else args.model, args.prompt,
                    max_tokens=args.max_tokens, **options
                )
                print(result.text)
                if result.truncated:
                    print("AI warning: response reached the provider's output limit; "
                          "try a higher --max-tokens value or a shorter request.",
                          file=sys.stderr)
            return 0
        except ai_gateway.AIError as error:
            print(f"AI error: {error}", file=sys.stderr)
            return 1
        except KeyboardInterrupt:
            return 130

    if args.native:
        if not native.interactive_terminal():
            print("Native mode requires an interactive terminal.", file=sys.stderr)
            return 2
        try:
            shell = native.resolve_native_shell()
            print(StartupBanner.render(
                TerminalRenderer(), ShellSession(), None, native_shell=shell.label
            ), flush=True)
            return native.launch_native(shell)
        except OSError as error:
            print(f"Native shell unavailable: {error}", file=sys.stderr)
            return 1

    MoxyShell().run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
