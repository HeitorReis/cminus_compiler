"""Execute the four compiled demonstrations against the checked microOS model."""

import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import tempfile

from operating_system.console import load_image
from operating_system.kernel import Machine, BLOCKED, TERMINATED
from operating_system.services import Services
from operating_system.storage.microfs import MicroFS


def verify(image: Path):
    words, data, names = load_image(image)
    expected_names = ["counter1", "counter2", "inputworker", "filedemo"]
    if names != expected_names:
        raise ValueError("this acceptance scenario requires the default four programs")
    with tempfile.TemporaryDirectory(prefix="microos-acceptance-") as directory:
        path = Path(directory) / "disk.img"
        filesystem = MicroFS(path).format()
        machine = Machine(words, data_images=data)
        outputs = [[] for _ in range(4)]
        services = Services(machine.handle_command, filesystem,
                            lambda pid, value: outputs[pid].append(value))
        traces = []
        input_delivered = False
        peers_progressed_while_blocked = False
        for _ in range(30000):
            entry = machine.step()
            if entry is not None:
                traces.append(entry)
            for _ in range(4):
                services.poll()
            if not input_delivered and all(machine.tasks[pid].state == TERMINATED
                                           for pid in (0, 1, 3)):
                if machine.tasks[2].state != BLOCKED:
                    raise AssertionError("input task did not remain blocked while peers finished")
                peers_progressed_while_blocked = True
                services.feed_input(2, -17)
                input_delivered = True
            if all(task.state == TERMINATED for task in machine.tasks):
                break
        else:
            raise AssertionError("demo did not terminate within the diagnostic instruction limit")
        expected = [[1, 2, 3, 4], [101, 102, 103, 104], [-17, 2], [3, 3]]
        if outputs != expected:
            raise AssertionError(f"incorrect compiled outputs: {outputs!r}")
        if any(task.exit_code != 0 for task in machine.tasks):
            raise AssertionError("compiled demo terminated with a fault")
        for pid in (0, 1):
            if sum(t["pid"] == pid and t["event"] == "yield" for t in traces) != 4:
                raise AssertionError("counter did not voluntarily yield four times")
        services.fs.flush()
        remounted = MicroFS(path).mount()
        if remounted.read_file("demo") != b"AB\n":
            raise AssertionError("file did not persist after remount")
        check = remounted.fsck()
        if not check.ok:
            raise AssertionError("filesystem is inconsistent")
        return {
            "status": "PASS", "evidence": "Python model, compiled C-minus programs",
            "manifest_sha256": hashlib.sha256(image.read_bytes()).hexdigest(),
            "programs": names, "outputs": outputs,
            "instruction_steps": machine.cycles,
            "peers_progressed_while_input_blocked": peers_progressed_while_blocked,
            "voluntary_yields": [t["pid"] for t in traces if t["event"] == "yield"],
            "exit_codes": [t.exit_code for t in machine.tasks],
            "persisted_file": "demo", "persisted_hex": "41420a", "fsck": asdict(check),
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, default=Path("operating_system/build/manifest.json"))
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    result = verify(args.image)
    rendered = json.dumps(result, indent=2) + "\n"
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered, encoding="utf-8")
    print(rendered, end="")


if __name__ == "__main__":
    main()
