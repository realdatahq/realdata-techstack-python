import argparse
import json
import sys

from . import PACKS_URL, Client, RealDataError, __version__, analyze


def main(argv=None):
    p = argparse.ArgumentParser(
        prog="realdata-techstack",
        description="Print what each site is built with as JSON. Every lookup needs a paid Real Data API key: " + PACKS_URL,
    )
    p.add_argument("targets", nargs="+", help="URLs or domains, or the word usage")
    p.add_argument("--native", action="store_true", help="Real Data's own answer (evidence, dates, email setup, SaaS accounts)")
    p.add_argument("--pretty", action="store_true", help="indent the JSON")
    p.add_argument("--key", help="API key (better: set REALDATA_API_KEY)")
    p.add_argument("--version", action="version", version=__version__)
    args = p.parse_args(argv)
    client = Client(api_key=args.key)
    try:
        if args.targets == ["usage"]:
            out = client.usage()
        elif args.native:
            out = [client.lookup(t) for t in args.targets]
        else:
            out = [analyze(t, client=client) for t in args.targets]
        if isinstance(out, list) and len(out) == 1:
            out = out[0]
        print(json.dumps(out, indent=2 if args.pretty else None))
        return 0
    except RealDataError as e:
        print("realdata-techstack: %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
