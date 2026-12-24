import argparse
import json
import os
import sys

from moxyshell import __version__
# Keep parser constants available, but defer command-only services and the
# virtual terminal engine until the corresponding command is selected.
from moxyshell.services import ai_gateway, native, ai_conversation, ai_providers, ai_suggest


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="moxyshell", description="MOXYSHELL virtual and native terminal"
    )
    parser.add_argument("--version", action="version", version=f"MOXYSHELL {__version__}")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--virtual", action="store_true", help="start the virtual shell (default)")
    modes.add_argument("--native", action="store_true", help="explicitly start a real OS shell")
    modes.add_argument("--root", action="store_true", help="explicitly request an administrator/root OS shell")
    parser.add_argument("--shell", choices=native.SHELL_CHOICES, help="select an installed native shell")
    parser.add_argument("--profiles", action="store_true", help="allow normal native shell startup profiles")
    parser.add_argument("--compact", action="store_true", help="short native startup banner without host probes")
    commands = parser.add_subparsers(dest="command")
    ai = commands.add_parser("ai", help="ask an explicitly selected AI endpoint (text only)")
    chat = commands.add_parser("ai-chat", help="interactive text conversation with a selected AI endpoint")
    suggest = commands.add_parser("ai-suggest", help="preview an OS-aware AI command; never executes it")
    action = commands.add_parser("ai-action", help="approve a supported read-only host action")
    create = commands.add_parser("ai-create", help="preview and approve creation of a new plain-text file")
    revise = commands.add_parser("ai-revise", help="review a diff and create a separate revised text copy")
    review = commands.add_parser("ai-review", help="review one code file with a local AI endpoint; never modifies files")
    summary = commands.add_parser("web-summary", help="retrieve a page and approve sharing its excerpt with AI")
    for command in (ai, chat, suggest, action, create, revise, review, summary):
        command.add_argument("--model")
        command.add_argument("--provider", choices=ai_providers.PROVIDERS)
        command.add_argument("--profile", help="explicitly select a saved AI profile")
        command.add_argument("--base-url")
        command.add_argument("--api-key-env", help="name of environment variable to use for authorization")
        command.add_argument("--timeout", type=float, default=30)
        command.add_argument("--max-tokens", type=int, default=ai_gateway.DEFAULT_MAX_TOKENS,
                             help="requested output token limit (1–8192; default 2048)")
        if command in (ai, chat):
            command.add_argument("--stream", action="store_true", help="display SSE response text as it arrives")
    ai.add_argument("prompt")
    review.set_defaults(timeout=120)
    review.add_argument("source", help="source file relative to the selected workspace")
    review.add_argument("--workspace", default=".", help="source workspace (default: current directory)")
    review.add_argument("--context", action="append", default=[], help="additional selected code or test file; repeat up to twice")
    review.add_argument("--question", default="Review correctness, readability, edge cases and missing tests.")
    summary.add_argument("url")
    summary.add_argument("--question", default="Summarize the source in concise natural language.")
    search = commands.add_parser("web-search", help="keyless Wikipedia search by default; optional SearXNG")
    research = commands.add_parser("web-research", help="search and review public source excerpts without AI")
    research.add_argument("--ai-profile", help="optional saved AI profile; SEND approval required for synthesis")
    for command in (search, research):
        command.add_argument("query")
        command.add_argument("--provider", choices=("searxng", "wikipedia"),
                             help="default Wikipedia, or SearXNG when --endpoint is supplied")
        command.add_argument("--endpoint", help="SearXNG origin (HTTPS or literal loopback HTTP); required for SearXNG")
        command.add_argument("--limit", type=int, default=5, help="1–10 results")
        command.add_argument("--timeout", type=float, default=30)
    read = commands.add_parser("web-read", help="retrieve bounded text from a user-selected HTTPS page")
    read.add_argument("url")
    read.add_argument("--timeout", type=float, default=30)
    crawl = commands.add_parser("web-crawl", help="crawl a bounded public HTTPS origin into a new local index")
    crawl.add_argument("url", help="public HTTPS URL or bare hostname")
    crawl.add_argument("--output", help="new JSON index file; default is the local managed index directory")
    crawl.add_argument("--max-pages", type=int, default=5)
    crawl.add_argument("--depth", type=int, default=1)
    crawl.add_argument("--timeout", type=float, default=15)
    local_search = commands.add_parser("search-local", help="search a selected local web index without network access")
    local_search.add_argument("query")
    index_selection = local_search.add_mutually_exclusive_group()
    index_selection.add_argument("--index", help="local JSON index; default is the latest managed index")
    index_selection.add_argument("--all", action="store_true", help="search all managed local indexes")
    local_search.add_argument("--limit", type=int, default=5)
    create.add_argument("--workspace", required=True)
    create.add_argument("--directory", default=".")
    create.add_argument("--filename", required=True)
    create.add_argument("--audit", action="store_true")
    create.add_argument("prompt")
    revise.add_argument("--workspace", required=True)
    revise.add_argument("--directory", default=".")
    revise.add_argument("--source", required=True)
    revise.add_argument("--filename", required=True, help="new revised .txt filename, never overwrites")
    revise.add_argument("--audit", action="store_true")
    revise.add_argument("prompt")
    action.add_argument("--audit", action="store_true", help="record approved action metadata locally")
    action.add_argument("--workspace", help="explicit local workspace root for read-only filesystem actions")
    action.add_argument("--directory", help="relative directory within --workspace (default: .)")
    action.add_argument("prompt", help="describe a read-only task; only the prompt and action catalog are sent")
    suggest.add_argument("prompt", help="describe the task; only this text and OS/shell family are sent")
    suggest.add_argument("--target", choices=tuple(ai_suggest.TARGETS), help="override the detected shell target")
    chat.add_argument("--history-turns", type=int, default=ai_conversation.DEFAULT_HISTORY_TURNS,
                      help="completed turns to retain in memory (0–16; default 8)")
    models = commands.add_parser("ai-models", help="list models from a selected AI endpoint")
    models.add_argument("--base-url")
    models.add_argument("--provider", choices=ai_providers.PROVIDERS)
    models.add_argument("--profile", help="explicitly select a saved AI profile")
    models.add_argument("--api-key-env", help="name of environment variable to use for authorization")
    models.add_argument("--timeout", type=float, default=30)
    profiles = commands.add_parser("ai-profile", help="manage local AI endpoint profiles")
    profile_commands = profiles.add_subparsers(dest="profile_action", required=True)
    add = profile_commands.add_parser("add", help="save a new profile (never overwrites)")
    add.add_argument("name")
    add.add_argument("--model", required=True)
    add.add_argument("--base-url")
    add.add_argument("--provider", choices=ai_providers.PROVIDERS, default=ai_providers.COMPATIBLE)
    add.add_argument("--api-key-env", help="environment variable NAME, not a key")
    profile_commands.add_parser("list")
    profile_commands.add_parser("show").add_argument("name")
    profile_commands.add_parser("remove").add_argument("name")
    audit = commands.add_parser("ai-audit", help="view local AI action audit metadata without network access")
    audit.add_argument("--limit", type=int, default=20, help="number of recent records (1–100)")
    diagnostics = commands.add_parser("doctor", help="show offline host and process diagnostics")
    diagnostics.add_argument("--json", action="store_true", help="emit versioned JSON diagnostics")
    bench = commands.add_parser("benchmark", help="measure fresh-process offline diagnostic performance")
    bench.add_argument("--samples", type=int, default=5, help="fresh processes to measure (3–20)")
    bench.add_argument("--json", action="store_true", help="emit versioned JSON benchmark results")
    monitor = commands.add_parser("monitor", help="read-only real system snapshot")
    monitor.add_argument("--interval", type=float, default=0.5, help="CPU sample seconds (0.1–5)")
    monitor.add_argument("--path", default=".", help="filesystem to inspect (existing local path recommended)")
    monitor.add_argument("--processes", type=int, default=0, help="list up to 50 processes by resident memory")
    monitor.add_argument("--nvidia-smi", help="explicit absolute path to a trusted NVIDIA utility")
    monitor.add_argument("--json", action="store_true", help="emit versioned JSON")
    download = commands.add_parser("download", help="download a real file from an explicit HTTPS URL")
    download.add_argument("url")
    download.add_argument("--output", required=True, help="new file in an existing local directory")
    download.add_argument("--sha256", help="expected SHA-256 (recommended)")
    download.add_argument("--max-mib", type=int, default=100, help="maximum download size in MiB (1–512)")
    download.add_argument("--timeout", type=float, default=30, help="socket timeout in seconds (1–120)")
    download.add_argument("--deadline", type=float, default=300, help="transfer time budget in seconds (1–1800; checked between reads)")
    updates = commands.add_parser("check-updates", help="check official published releases without installing")
    updates.add_argument("--include-prerelease", action="store_true", help="include preview releases")
    integrity = commands.add_parser("verify-dist", help="check built distributions against a selected source tree offline")
    integrity.add_argument("--directory", default="dist", help="directory containing exactly one wheel and source archive")
    integrity.add_argument("--source", default=".", help="source tree used to build the distributions")
    args = parser.parse_args(argv)

    if args.command and (args.virtual or args.native or args.root or args.shell is not None or args.profiles or args.compact):
        parser.error("Use subcommands without shell mode or native shell options")
    if not args.command and not (args.virtual or args.native or args.root):
        preference = os.environ.get("MOXYSHELL_DEFAULT_MODE", "virtual")
        if preference not in ("virtual", "native"):
            parser.error("MOXYSHELL_DEFAULT_MODE must be virtual or native")
        args.native = preference == "native"
    if (args.shell is not None or args.profiles) and not args.native:
        parser.error("--shell and --profiles require native mode; root mode uses its fixed OS shell")
    if args.compact and not args.native:
        parser.error("--compact requires native mode")

    if args.command == "ai-audit":
        from moxyshell.services import ai_audit
        try:
            print(ai_audit.render(ai_audit.AuditStore().recent(args.limit)))
            return 0
        except ai_gateway.AIError as error:
            print(f"Audit error: {error}", file=sys.stderr)
            return 1

    if args.command in ("web-crawl", "search-local"):
        from moxyshell.services import web_crawl
        try:
            if args.command == "web-crawl":
                url = web_crawl.cli_url(args.url)
                options = dict(max_pages=args.max_pages, depth=args.depth, timeout=args.timeout)
                if args.output is None:
                    from moxyshell.services.web_indexes import ManagedIndexes
                    print(ManagedIndexes().build(url, **options))
                else:
                    print(web_crawl.build(url, args.output, **options))
            elif args.index is None:
                from moxyshell.services.web_indexes import ManagedIndexes
                store = ManagedIndexes()
                if args.all:
                    print(store.search_all(args.query, limit=args.limit))
                else:
                    print(store.search(args.query, limit=args.limit))
            else:
                print(web_crawl.search(args.index, args.query, limit=args.limit))
            return 0
        except ai_gateway.AIError as error:
            print(f"Web error: {error}", file=sys.stderr)
            return 1
        except KeyboardInterrupt:
            return 130

    if args.command in ("web-search", "web-research", "web-read"):
        from moxyshell.services import web_info
        try:
            if args.command in ("web-search", "web-research"):
                if args.command == "web-research":
                    if not native.interactive_terminal():
                        raise web_info.WebError("Research requires an interactive terminal to select sources")
                    if not 1 <= args.timeout <= 30:
                        raise web_info.WebError("Research timeout must be 1-30 seconds per request")
                    from moxyshell.services import web_crawl
                    web_crawl._query_terms(args.query, args.limit)
                    research_profile = research_settings = None
                    if args.ai_profile is not None:
                        from moxyshell.services import ai_profiles, research_synthesis
                        research_profile = ai_profiles.ProfileStore().get(args.ai_profile)
                        research_settings = research_synthesis.options(research_profile, args.timeout)
                provider = args.provider or ("searxng" if args.endpoint is not None else "wikipedia")
                if provider == "wikipedia":
                    if args.endpoint is not None:
                        raise web_info.WebError("Wikipedia uses its fixed official HTTPS endpoint; omit --endpoint")
                    from moxyshell.services import web_search
                    results = web_search.wikipedia(args.query, limit=args.limit, timeout=args.timeout)
                    label = "Wikipedia"
                else:
                    if args.endpoint is None:
                        raise web_info.WebError("SearXNG search requires --endpoint; omit --provider for free Wikipedia knowledge search")
                    results = web_info.search(args.query, args.endpoint, limit=args.limit, timeout=args.timeout)
                    label = "SearXNG"
                if args.command == "web-research":
                    from moxyshell.services import web_research
                    return web_research.run(args.query, results, provider=label, timeout=args.timeout,
                                            ai_profile=research_profile, ai_settings=research_settings)
                print(web_info.render_search(results, provider=label))
            else:
                print(web_info.render_page(web_info.read_page(args.url, timeout=args.timeout)))
            return 0
        except ai_gateway.AIError as error:
            print(f"Web error: {error}", file=sys.stderr)
            return 1
        except KeyboardInterrupt:
            return 130

    if args.command == "monitor":
        from moxyshell.services import monitor
        try:
            data = monitor.snapshot(interval=args.interval, path=args.path,
                                    processes=args.processes, nvidia_smi=args.nvidia_smi)
            print(json.dumps(data, indent=2) if args.json else monitor.render(data))
            return 0
        except monitor.MonitorError as error:
            print(f"Monitor error: {error}", file=sys.stderr)
            return 1
        except KeyboardInterrupt:
            return 130

    if args.command == "download":
        from moxyshell.services import real_download
        try:
            result = real_download.retrieve(
                args.url, args.output, sha256=args.sha256, max_mib=args.max_mib,
                timeout=args.timeout, deadline=args.deadline, progress=real_download.Progress(),
            )
            print(f"Downloaded: {ascii(str(result.path))}")
            print(f"Bytes: {result.size} | Seconds: {result.elapsed:.2f}")
            print(f"SHA256: {result.sha256}")
            print("Expected checksum matched." if args.sha256 else "Checksum computed only; authenticity not verified.")
            return 0
        except real_download.DownloadError as error:
            print(f"Download error: {error}", file=sys.stderr)
            return 1
        except KeyboardInterrupt:
            print("Download interrupted.", file=sys.stderr)
            return 130

    if args.command == "check-updates":
        from moxyshell.services import update_check
        try:
            print(update_check.check(include_prerelease=args.include_prerelease))
            return 0
        except update_check.UpdateError as error:
            print(f"Update check error: {error}", file=sys.stderr)
            return 1
        except KeyboardInterrupt:
            return 130

    if args.command == "verify-dist":
        from moxyshell.services import distribution_integrity
        try:
            print(distribution_integrity.render(distribution_integrity.verify(args.directory, args.source)))
            return 0
        except distribution_integrity.IntegrityError as error:
            print(f"Distribution error: {error}", file=sys.stderr)
            return 1

    if args.command == "benchmark":
        from moxyshell.services import benchmark
        try:
            data = benchmark.measure(args.samples)
            print(json.dumps(data, indent=2) if args.json else benchmark.render(data))
            return 0
        except benchmark.BenchmarkError as error:
            print(f"Benchmark error: {error}", file=sys.stderr)
            return 1
        except KeyboardInterrupt:
            return 130

    if args.command == "doctor":
        from moxyshell.services import doctor
        print(json.dumps(doctor.metrics(), indent=2) if args.json else doctor.report())
        return 0

    if args.command == "ai-profile":
        from moxyshell.services import ai_profiles
        try:
            store = ai_profiles.ProfileStore()
            if args.profile_action == "add":
                store.add(args.name, ai_profiles.AIProfile(args.model, args.base_url, args.api_key_env, args.provider))
                print("AI profile saved.")
            elif args.profile_action == "list":
                print("\n".join(store.names()))
            elif args.profile_action == "show":
                profile = store.get(args.name)
                print(f"Provider: {profile.provider}\nModel: {profile.model}\nEndpoint: {ai_gateway.display_text(profile.base_url)}\n"
                      f"API key environment variable: {profile.api_key_env or '(none)'}")
            else:
                store.remove(args.name)
                print("AI profile removed.")
            return 0
        except ai_gateway.AIError as error:
            print(f"AI profile error: {error}", file=sys.stderr)
            return 1

    if args.command in ("ai", "ai-models", "ai-chat", "ai-suggest", "ai-action", "ai-create", "ai-revise", "ai-review", "web-summary"):
        if args.profile is not None and (args.provider is not None or args.base_url is not None or args.api_key_env is not None
                                         or getattr(args, "model", None) is not None):
            parser.error("--profile cannot be combined with --provider, --model, --base-url or --api-key-env")
        if args.command in ("ai", "ai-chat", "ai-suggest", "ai-action", "ai-create", "ai-revise", "ai-review", "web-summary") and args.profile is None and args.model is None:
            parser.error(f"{args.command} requires --model or --profile")
        if args.command == "ai-chat" and not native.interactive_terminal():
            print("AI chat requires an interactive terminal.", file=sys.stderr)
            return 2
        if args.command in ("ai-action", "ai-create", "ai-revise", "ai-review", "web-summary") and not native.interactive_terminal():
            print("AI actions require an interactive terminal.", file=sys.stderr)
            return 2
        if args.command == "ai-action" and args.directory is not None and args.workspace is None:
            parser.error("--directory requires --workspace")
        from moxyshell.services import ai_profiles, ai_actions, ai_audit, workspace_scope, ai_create, ai_revise
        try:
            scope = None
            if args.command in ("ai-action", "ai-create", "ai-revise") and args.workspace is not None:
                scope = workspace_scope.WorkspaceScope.prepare(args.workspace, args.directory if args.directory is not None else ".")
            if args.command == "ai-create":
                ai_create.pending_path(scope, args.filename)
            profile = ai_profiles.ProfileStore().get(args.profile) if args.profile is not None else None
            provider = profile.provider if profile else (args.provider or ai_providers.COMPATIBLE)
            key_env = profile.api_key_env if profile else args.api_key_env
            base_url = ai_providers.resolve_endpoint(provider, profile.base_url if profile else args.base_url, key_env)
            options = dict(base_url=base_url, api_key_env=key_env, timeout=args.timeout)
            if args.command == "ai-models":
                names = ai_providers.list_models(provider, **options)
                if names:
                    print("\n".join(names))
                else:
                    print("No models advertised by the endpoint.", file=sys.stderr)
            elif args.command == "web-summary":
                from moxyshell.services import web_info
                model = profile.model if profile else args.model
                return web_info.summarize(args.url, args.question, provider, model, max_tokens=args.max_tokens, **options)
            elif args.command == "ai-review":
                from moxyshell.services import ai_code_review
                model = profile.model if profile else args.model
                return ai_code_review.run(args.workspace, args.source, provider, model, args.question,
                                          context=args.context, max_tokens=args.max_tokens, **options)
            elif args.command == "ai-revise":
                model = profile.model if profile else args.model
                return ai_revise.run(scope, args.source, args.filename, provider, model, args.prompt,
                                     audit=ai_audit.AuditStore() if args.audit else None, max_tokens=args.max_tokens, **options)
            elif args.command == "ai-create":
                model = profile.model if profile else args.model
                payload = ai_create.draft(provider, model, args.prompt, max_tokens=args.max_tokens, **options)
                return ai_create.run(scope, args.filename, payload, audit=ai_audit.AuditStore() if args.audit else None)
            elif args.command == "ai-action":
                model = profile.model if profile else args.model
                selected = ai_actions.choose(provider, model, args.prompt, workspace_only=scope is not None, max_tokens=args.max_tokens, **options)
                return ai_actions.run(selected, audit=ai_audit.AuditStore() if args.audit else None, scope=scope)
            elif args.command == "ai-suggest":
                try:
                    target = args.target or ai_suggest.detect_target()
                except OSError:
                    raise ai_gateway.AIError("No supported native shell found; specify --target") from None
                model = profile.model if profile else args.model
                result = ai_suggest.suggest(provider, model, args.prompt, target,
                                            max_tokens=args.max_tokens, **options)
                print(ai_suggest.render(result, target))
            elif args.command == "ai-chat":
                conversation = ai_conversation.Conversation(
                    profile.model if profile else args.model, max_tokens=args.max_tokens,
                    history_turns=args.history_turns, stream=args.stream,
                    profile_name=args.profile, provider=provider, **options,
                )
                return ai_conversation.run(conversation)
            else:
                model = profile.model if profile else args.model
                if args.stream:
                    try:
                        result = ai_providers.stream_response(
                            provider, model, [{"role": "user", "content": args.prompt}],
                            on_text=lambda text: print(ai_gateway.display_text(text), end="", flush=True),
                            max_tokens=args.max_tokens, **options,
                        )
                    finally:
                        print(flush=True)
                else:
                    result = ai_providers.chat_response(provider, model, args.prompt,
                                                      max_tokens=args.max_tokens, **options)
                    print(ai_gateway.display_text(result.text))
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

    if args.root:
        if not native.interactive_terminal():
            print("Root mode requires an interactive terminal.", file=sys.stderr)
            return 2
        from moxyshell.services import native_root
        print("MOXYSHELL | Root / Administrator requested", flush=True)
        print("Elevated commands can change or delete system files. OS authorization applies. Type exit to leave.", flush=True)
        try:
            return native_root.launch_root()
        except native_root.ElevationCancelled as error:
            print(str(error), file=sys.stderr)
            return 130
        except OSError as error:
            print(f"Root shell unavailable: {error}", file=sys.stderr)
            return 1

    if args.native:
        if not native.interactive_terminal():
            print("Native mode requires an interactive terminal.", file=sys.stderr)
            return 2
        from moxyshell.ui.banner import StartupBanner
        from moxyshell.ui.terminal import TerminalRenderer
        try:
            choice = args.shell or os.environ.get("MOXYSHELL_NATIVE_SHELL", "auto")
            shell = native.resolve_native_shell(choice=choice, profiles=args.profiles)
            print(StartupBanner.render_native(
                TerminalRenderer(), shell.label, compact=args.compact
            ), flush=True)
            if args.profiles:
                print("Normal shell startup settings are enabled by request; OS policy still applies.", flush=True)
            return native.launch_selected(shell)
        except OSError as error:
            print(f"Native shell unavailable: {error}", file=sys.stderr)
            return 1

    from moxyshell.core.shell import MoxyShell
    MoxyShell().run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
