import assert from "node:assert/strict";
import test from "node:test";
import {
  buildDefaultProjectPath,
  sanitizeProjectFolderName,
  validateProjectPathInput,
} from "./project_startup.ts";

test("sanitizeProjectFolderName strips accents and special characters", () => {
  assert.equal(sanitizeProjectFolderName("Mi Reel #1 (Final)!"), "mi_reel_1_final");
  assert.equal(sanitizeProjectFolderName("Video Rápido"), "video_rapido");
  assert.equal(sanitizeProjectFolderName("   "), "mi_video");
});

test("buildDefaultProjectPath respects Windows and POSIX separators", () => {
  assert.equal(
    buildDefaultProjectPath("C:\\Users\\victo\\videdit_projects", "Mi Video"),
    "C:\\Users\\victo\\videdit_projects\\mi_video\\project.json"
  );
  assert.equal(
    buildDefaultProjectPath("/home/user/videdit_projects/", "Demo 01"),
    "/home/user/videdit_projects/demo_01/project.json"
  );
});

test("validateProjectPathInput checks non-empty .json extension", () => {
  assert.equal(validateProjectPathInput("C:\\proj\\project.json"), null);
  assert.ok(validateProjectPathInput("") !== null);
  assert.ok(validateProjectPathInput("C:\\proj\\video.mp4") !== null);
});
