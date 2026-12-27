"""Initialize missing native state without replacing operator configuration."""
import os
from pathlib import Path
os.umask(0o077)
for name in ("noderef", "state", "run", "store", "plugins", "tmp", "complete", "logs"):
    (Path("/data") / name).mkdir(exist_ok=True)
for name, source in (("freenet.ini", "/app/freenet.ini.example"), ("noderef/seednodes.fref", "/app/seednodes.fref")):
    target = Path("/data") / name
    try:
        with target.open("xb") as f:
            f.write(Path(source).read_bytes())
    except FileExistsError:
        pass
os.execvp("java", ["java", "-Xms64m", "-Xmx512m", "-XX:ActiveProcessorCount=2", "-Xss512k", "-Djava.library.path=/usr/lib/jni",
    "--add-opens=java.base/java.lang=ALL-UNNAMED", "--add-opens=java.base/java.util=ALL-UNNAMED",
    "--add-opens=java.base/java.io=ALL-UNNAMED", "-cp", "/usr/share/java/*",
    "freenet.node.NodeStarter", "/data/freenet.ini"])
