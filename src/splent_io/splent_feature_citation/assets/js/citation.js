// citation's dialogs and its "Cite us" page. Each [data-citation-source]
// holds the address of a work, with __FORMAT__ in place of the format; its
// [data-citation-format] buttons fetch the work in that format when one is
// picked, and the text goes into its [data-citation-text] as text, never as
// markup. [data-citation-copy] copies it and [data-citation-download]
// downloads it as a file.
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
            return;
        }
        const copy = event.target.closest("[data-citation-copy]");
        if (copy) {
            const source = copy.closest("[data-citation-source]");
            const out = source && source.querySelector("[data-citation-text]");
            if (!out || !navigator.clipboard) return;
            navigator.clipboard.writeText(out.textContent).then(() => {
                const label = copy.textContent;
                copy.textContent = copy.dataset.copiedLabel || label;
                setTimeout(() => { copy.textContent = label; }, 1500);
            });
        }
    });
})();
