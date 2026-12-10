// Copy buttons for ready-to-post hooks on hub pages (On This Day).
document.querySelectorAll("[data-copy]").forEach((b) => b.addEventListener("click", async () => {
  const t = b.getAttribute("data-copy");
  try { await navigator.clipboard.writeText(t); } catch (e) { const ta = document.createElement("textarea"); ta.value = t; document.body.appendChild(ta); ta.select(); document.execCommand("copy"); ta.remove(); }
  b.textContent = "Copied ✓"; setTimeout(() => b.textContent = "Copy", 1500);
}));
