import fs from "node:fs/promises";
import path from "node:path";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";

const projectRoot = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const pythonScript = path.join(projectRoot, "scripts", "generate-planes-of-existence-blender.py");
const outputGlb = path.join(projectRoot, "public", "models", "planes-of-existence.glb");
const outputBlend = path.join(projectRoot, "blender", "planes-of-existence.blend");
const useBackground = process.env.BLENDER_BACKGROUND === "1";

const blenderCandidates = [
  process.env.BLENDER_BIN,
  "/Applications/Blender.app/Contents/MacOS/Blender",
  "blender"
].filter(Boolean);

async function findBlender() {
  for (const candidate of blenderCandidates) {
    if (candidate === "blender") {
      return candidate;
    }

    try {
      await fs.access(candidate);
      return candidate;
    } catch {
      // Try the next candidate.
    }
  }

  throw new Error("Unable to locate Blender. Set BLENDER_BIN or install Blender.app.");
}

function run(command, args) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, {
      cwd: projectRoot,
      stdio: "inherit"
    });

    child.on("error", reject);
    child.on("exit", (code) => {
      if (code === 0) {
        resolve();
        return;
      }

      reject(new Error(`Blender exited with code ${code}`));
    });
  });
}

const blenderBin = await findBlender();

await fs.mkdir(path.dirname(outputGlb), { recursive: true });
await fs.mkdir(path.dirname(outputBlend), { recursive: true });

await run(blenderBin, [
  ...(useBackground ? ["--background"] : []),
  "--factory-startup",
  "--python",
  pythonScript,
  "--",
  outputGlb,
  outputBlend
]);
