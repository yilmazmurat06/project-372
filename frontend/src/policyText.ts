import type { PolicyChunk } from "./types";

// backend/workdesk/ai.py chunks(): ardışık parçalar bu kadar karakter örtüşür.
const OVERLAP = 200;

/** Parçaları tek metne birleştirir (örtüşen kısım bir kez yazılır) ve alıntılanan parçayı ayırır. */
export function splitPolicyText(chunks: PolicyChunk[], citedNo: number | null) {
  let text = "";
  let previous = "";
  let start = 0;
  let end = 0;
  for (const chunk of chunks) {
    // Backend karakter sayar; Array.from, iki birimlik karakterleri ortadan bölmez.
    const head = Array.from(chunk.content).slice(0, OVERLAP).join("");
    const shared = previous.endsWith(head) ? head.length : 0;
    // Örtüşmeyen parçalar (ör. data-gen paragrafları) boş satırla ayrılır.
    if (text && !shared) text += "\n\n";
    if (chunk.chunk_no === citedNo) {
      start = text.length - shared;
      end = start + chunk.content.length;
    }
    text += chunk.content.slice(shared);
    previous = chunk.content;
  }
  return { before: text.slice(0, start), cited: text.slice(start, end), after: text.slice(end) };
}
