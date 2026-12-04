"""Read image repositories and commit registry-verified digests for one environment."""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

COMPONENTS = ("web",) if os.environ.get("DELIVERY_COMPONENTS") == "web" else ("web", "api")


def main():
    env = os.environ["TARGET_ENV"]
    if env not in {"local", "staging", "seoul"}:
        raise SystemExit(f"Unknown environment: {env}")
    repo = Path("gitops" if env != "staging" else os.environ["VVUE_GITOPS_DIR"]).resolve()
    path = f"apps/environments/{env}/values.yaml"
    values = repo / path

    def git(*args):
        return subprocess.check_output(["git", "-C", repo, *args], text=True).strip()

    if env != "staging" and git("branch", "--show-current") != "master":
        raise SystemExit("This environment tracks GitHub master.")
    if env == "staging" and git("branch", "--show-current") in {"", "master", "main"}:
        raise SystemExit("Use a feature branch for a staging promotion.")
    if git("status", "--porcelain", "--", path):
        raise SystemExit(f"Commit or move pending edits to {path} before running the job.")

    config = yaml.safe_load(values.read_text())
    operation = sys.argv[1]
    if operation == "plan":
        if env == "staging":
            local = yaml.safe_load((repo / "apps/environments/local/values.yaml").read_text())
            image = local["web"]["image"]
            Path("web.promotion-source").write_text(f"{image['repository']}@{image['digest']}\n")
        for name in COMPONENTS:
            repository = config[name]["image"]["repository"]
            if env == "seoul" and "/" not in repository:
                # On first delivery the running tag still belongs to the node.
                project = os.environ["VVUE_SEOUL_HARBOR_PROJECT"].rstrip("/")
                repository = f"{project}/vvue-{'fe' if name == 'web' else 'be'}"
            registry, slash, _ = repository.partition("/")
            if not slash or registry.split(":")[0].endswith(".invalid"):
                raise SystemExit(f"Configure a reachable Harbor repository for {env}/{name}.")
            Path(f"{name}.repository").write_text(repository + "\n")
        Path("values.before").write_text(git("rev-parse", f"HEAD:{path}"))
        return

    if operation != "commit":
        raise SystemExit(f"Unknown operation: {operation}")
    if Path("values.before").read_text() != git("rev-parse", f"HEAD:{path}"):
        raise SystemExit("The environment values changed while the images were building. Rerun the job.")
    for name in COMPONENTS:
        digest = Path(f"{name}.digest").read_text().strip()
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
            raise SystemExit(f"Invalid registry digest for {name}")
        image = config[name]["image"]
        image["digest"] = digest
        if env == "seoul":
            image["repository"] = Path(f"{name}.repository").read_text().strip()
            image.pop("tag", None)

    if env == "seoul":
        if any(not config[name]["image"].get("digest") for name in ("api", "web")):
            raise SystemExit("The first Seoul delivery must publish both images.")
        config.update(imagePullSecret="vvue-harbor-pull", imagePullPolicy="Always")

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml") as rendered_values:
        yaml.safe_dump(config, rendered_values, sort_keys=False)
        rendered_values.flush()
        subprocess.run(["helm", "lint", "--strict", repo / "apps/charts/vvue-app",
                        "-f", rendered_values.name], check=True)
        values.write_bytes(Path(rendered_values.name).read_bytes())

    if git("diff", "--name-only", "--", path):
        tickets = []
        for component in COMPONENTS:
            subject = subprocess.check_output(
                ["git", "-C", component, "log", "-1", "--format=%s"], text=True
            )
            match = re.match(r"([A-Z][A-Z0-9]+-\d+) ", subject)
            if match and match[1] not in tickets:
                tickets.append(match[1])
        title = " ".join([*tickets, f"Deploy VVUE images to {env}"])
        git("commit", "--only", "-m", title, "--", path)
    print(f"GitOps {env} desired state: {git('rev-parse', 'HEAD')}")


if __name__ == "__main__":
    main()
