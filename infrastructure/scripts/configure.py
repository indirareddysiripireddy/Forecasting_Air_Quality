"""Create private local configuration once; never overwrite existing credentials."""

import argparse
import os
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def create_config(mode, root=ROOT):
    target = root / (".env.docker" if mode == "docker" else ".env")
    template = root / (
        "infrastructure/docker/.env.example" if mode == "docker" else ".env.example"
    )
    content = template.read_text(encoding="utf-8")
    keys = ["JWT_SIGNING_SECRET", "ML_ARTIFACT_SIGNING_SECRET"]
    if mode == "docker":
        keys.append("POSTGRES_PASSWORD")
    for key in keys:
        content = content.replace(
            f"\n{key}=\n", f"\n{key}={secrets.token_urlsafe(48)}\n"
        )
    # O_EXCL also prevents a race from replacing a working configuration.
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as file:
        file.write(content)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["native", "docker"])
    args = parser.parse_args()
    try:
        target = create_config(args.mode)
    except FileExistsError:
        raise SystemExit(
            "Configuration already exists; preserved unchanged. Edit it privately."
        ) from None
    print(f"Created {target.name}; secret values are not printed.")
    if args.mode == "native":
        print(
            "Configure DATABASE_URL privately before migrating. On Windows, restrict file ACLs."
        )


if __name__ == "__main__":
    main()
