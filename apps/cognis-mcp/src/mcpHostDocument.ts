import { isManagedForWorkspace, isCognisOwnedMarker } from "./mcpManagedEntry";
import { envMatchesRepo } from "./mcpEnv";
import { isCognisMcpServerName } from "./mcpServerName";
import type { McpServerBlock } from "./types";

type Document = Record<string, unknown>;
type ServerMap = Record<string, McpServerBlock>;
export const serverKey = (host: string) => host === "vscode" ? "servers" : "mcpServers";

export function serverMap(doc: Document, key: string): ServerMap {
  const map = doc[key];
  if (map === undefined) return {};
  if (!map || typeof map !== "object" || Array.isArray(map)) {
    throw new Error(`Invalid MCP config: ${key} must be an object. No changes written.`);
  }
  return map as ServerMap;
}

export function belongsToRepo(name: string, block: McpServerBlock, root: string, workspaceKey: string): boolean {
  return isManagedForWorkspace(block, workspaceKey) ||
    (!isCognisOwnedMarker(block) && isCognisMcpServerName(name) && envMatchesRepo(root, block?.env ?? {}));
}

/** 0.1.0 wrote Cursor's key even in VS Code. Never import another provider's entries. */
export function removeLegacyVSCodeEntries(doc: Document, host: string, root: string, workspaceKey: string): void {
  if (host !== "vscode" || doc.mcpServers === undefined) return;
  const legacy = serverMap(doc, "mcpServers");
  for (const [name, block] of Object.entries(legacy)) {
    if (belongsToRepo(name, block, root, workspaceKey)) delete legacy[name];
  }
  if (!Object.keys(legacy).length) delete doc.mcpServers;
}

export function hostBlock(host: string, block: McpServerBlock): McpServerBlock {
  return host === "vscode" && block.command ? { ...block, type: "stdio" } : block;
}
