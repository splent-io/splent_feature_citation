// citation's dialogs and its "Cite us" page. Each [data-citation-source]
// holds the address of a work, with __FORMAT__ in place of the format; its
// [data-citation-format] buttons fetch the work in that format when one is
// picked, and the text goes into its [data-citation-text] as text, never as
// markup. It opens on its [data-citation-default] format. Its copy button is
// the framework's data-copy-target, enabled once the text is there, and
// [data-citation-download] downloads it as a file.
(function () {
    if (window.splentCitation) return;  // the dataset page and the home may both load it
    window.splentCitation = true;

    function addressOf(source, format) {
        return source.dataset.citationSource.replace("__FORMAT__", encodeURIComponent(format));
    }

    function pick(source, button) {
        const format = button.dataset.citationFormat;
        const out = source.querySelector("[data-citation-text]");
        const copy = source.querySelector("[data-citation-copy]");
        const download = source.querySelector("[data-citation-download]");
        source.querySelectorAll("[data-citation-format]").forEach((b) => {
            const on = b === button;
            b.classList.toggle("active", on);
            b.setAttribute("aria-pressed", String(on));
        });
        out.classList.remove("d-none");
        out.textContent = "…";
        fetch(addressOf(source, format), { credentials: "same-origin" })
            .then((r) => (r.ok ? r.text() : Promise.reject(r.status)))
            .then((body) => {
                out.textContent = body;
                if (copy) copy.disabled = false;
                if (download) {
                    download.href = addressOf(source, format) + "?download=1";
                    download.classList.remove("disabled");
                    download.removeAttribute("aria-disabled");
                }
            })
            .catch(() => { out.textContent = "The citation could not be loaded. Try again."; });
    }

    document.addEventListener("click", (event) => {
        const button = event.target.closest("[data-citation-format]");
        if (button) {
            const source = button.closest("[data-citation-source]");
            if (source) pick(source, button);
        }
        // Copying is the framework's data-copy-target (splent-ui.js).
    });

    // A source opens on its default format, fetched: in a dialog when the
    // dialog opens, on a page at once.
    function pickDefault(source) {
        if (source.querySelector("[data-citation-format].active")) return;
        const first = source.querySelector("[data-citation-default]")
            || source.querySelector("[data-citation-format]");
        if (first) pick(source, first);
    }

    document.addEventListener("shown.bs.modal", (event) => {
        event.target.querySelectorAll("[data-citation-source]").forEach(pickDefault);
    });
    document.addEventListener("shown.bs.tab", (event) => {
        const pane = document.querySelector(event.target.dataset.bsTarget || "");
        if (pane && pane.matches("[data-citation-source]")) pickDefault(pane);
    });
    function onPage() {
        document.querySelectorAll("[data-citation-source]").forEach((source) => {
            if (!source.closest(".modal") && !source.closest(".tab-pane:not(.active)")) pickDefault(source);
        });
    }
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", onPage);
    else onPage();
})();
