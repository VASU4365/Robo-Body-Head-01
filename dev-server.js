const { spawn } = require("node:child_process");
const path = require("node:path");

const root = __dirname;
const python = {
  college: path.join(root, "college-ai-assistant", ".venv", "Scripts", "python.exe"),
  bridge: "python",
};

const servers = [
  {
    name: "College AI",
    python: python.college,
    cwd: path.join(root, "college-ai-assistant"),
    args: ["-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8001"],
  },
  {
    name: "RoboBuddy Bridge",
    python: python.bridge,
    cwd: path.join(root, "robot-head"),
    args: [
      "-m",
      "uvicorn",
      "esp32_bridge.server.app:app",
      "--host",
      "0.0.0.0",
      "--port",
      "8000",
    ],
  },
];

const children = servers.map((server) => {
  const child = spawn(server.python, server.args, {
    cwd: server.cwd,
    stdio: ["ignore", "pipe", "pipe"],
  });

  child.stdout.on("data", (chunk) => {
    process.stdout.write(`[${server.name}] ${chunk}`);
  });
  child.stderr.on("data", (chunk) => {
    process.stderr.write(`[${server.name}] ${chunk}`);
  });
  child.on("exit", (code, signal) => {
    console.log(`[${server.name}] stopped (code=${code}, signal=${signal})`);
  });

  return child;
});

console.log("Starting College AI on http://127.0.0.1:8001");
console.log("Starting RoboBuddy Bridge on http://127.0.0.1:8000");
console.log("Press Ctrl+C to stop both servers.");

function stopChildren() {
  for (const child of children) {
    if (!child.killed) {
      child.kill();
    }
  }
  setTimeout(() => process.exit(0), 500);
}

process.on("SIGINT", stopChildren);
process.on("SIGTERM", stopChildren);
