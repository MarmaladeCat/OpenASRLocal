"""Set the standalone WebUI's data directory while preserving CLI subcommands."""
import sys
from pathlib import Path

if __name__ == "__main__":
    app = Path(__file__).resolve().parent
    from openlocalasr.entrypoints.offline_cli import main
    from openlocalasr.foundation.certificates import configure_certificates

    configure_certificates()
    arguments = sys.argv[1:]
    if not arguments or arguments[0] not in {"model", "bundle", "-h", "--help"}:
        if arguments and arguments[0] == "web":
            arguments = arguments[1:]
        arguments = ["--work-dir", str(app.parent / "LocalASREnv-0.15.0"),
                     *(arguments or ["--open-browser"])]
    main(arguments)
