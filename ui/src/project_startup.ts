/**
 * Utilidades puras para construir y validar rutas de proyectos desde la UI.
 */

export function sanitizeProjectFolderName(name: string): string {
  const normalized = name
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9_-]+/g, "_")
    .replace(/^_+|_+$/g, "");
  return normalized || "mi_video";
}

export function buildDefaultProjectPath(
  defaultDir: string | undefined,
  projectName: string
): string {
  const folder = sanitizeProjectFolderName(projectName);
  const base = (defaultDir || "").trim();
  if (!base) {
    return `${folder}/project.json`;
  }
  const isWin = base.includes("\\") || /^[a-zA-Z]:/.test(base);
  const sep = isWin ? "\\" : "/";
  const trimmedBase = base.replace(/[\\/]+$/, "");
  return `${trimmedBase}${sep}${folder}${sep}project.json`;
}

export function validateProjectPathInput(path: string): string | null {
  const trimmed = path.trim();
  if (!trimmed) {
    return "Indica la ruta del archivo de proyecto (.json).";
  }
  if (!trimmed.toLowerCase().endsWith(".json")) {
    return "El archivo de proyecto debe terminar en .json.";
  }
  return null;
}
