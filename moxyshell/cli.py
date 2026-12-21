import argparse
import sys

from moxyshell.core.shell import MoxyShell
from moxyshell.core.session import ShellSession
from moxyshell.services import ai_gateway, native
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
    ai.add_argument("--model", required=True)
    ai.add_argument("--base-url", default=ai_gateway.DEFAULT_BASE_URL)
    ai.add_argument("--api-key-env", help="name of environment variable to use for authorization")
    ai.add_argument("--timeout", type=float, default=30)
    ai.add_argument("--max-tokens", type=int, default=ai_gateway.DEFAULT_MAX_TOKENS,
                    help="requested output token limit (1–8192; default 2048)")
    ai.add_argument("prompt")
    models = commands.add_parser("ai-models", help="list models from a selected AI endpoint")
    models.add_argument("--base-url", default=ai_gateway.DEFAULT_BASE_URL)
    models.add_argument("--api-key-env", help="name of environment variable to use for authorization")
    models.add_argument("--timeout", type=float, default=30)
    args = parser.parse_args(argv)

    if args.command in ("ai", "ai-models"):
        if args.virtual or args.native:
            parser.error("Use AI commands without a shell mode flag")
        try:
            options = dict(base_url=args.base_url, api_key_env=args.api_key_env,
                           timeout=args.timeout)
            if args.command == "ai-models":
                names = ai_gateway.list_models(**options)
                if names:
                    print("\n".join(names))
                else:
                    print("No models advertised by the endpoint.", file=sys.stderr)
            else:
                result = ai_gateway.chat_response(
                    args.model, args.prompt, max_tokens=args.max_tokens, **options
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
