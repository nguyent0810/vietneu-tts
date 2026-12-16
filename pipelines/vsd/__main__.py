import sys

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1].startswith("autoloop-"):
        from .auto.loop import main as autoloop_main
        raise SystemExit(autoloop_main(sys.argv[1:]))
    from .pipeline import main
    raise SystemExit(main())
