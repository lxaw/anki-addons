// Calm Background: a looping video behind the page, with Anki's colour tinted over it.
// settings = { src: "video url, or empty for off", opacity: 0..1 }
window.calmBackground = {
  apply(settings) {
    const ID = "calm-background";
    let root = document.getElementById(ID);

    if (!settings.src) {
      if (root) root.remove();
      return;
    }

    if (!root) {
      root = document.createElement("div");
      root.id = ID;
      // The rules live inside the element, so removing it restores the page.
      // Card templates usually paint .card white, hence the !important.
      root.innerHTML = `
        <style>
          html, body, body.card, body.card.nightMode, .card {
            background: transparent !important;
          }
          #${ID} {
            position: fixed; inset: 0; z-index: -1;
            overflow: hidden; pointer-events: none;
          }
          #${ID} video, #${ID} .tint {
            position: absolute; inset: 0; width: 100%; height: 100%;
          }
          #${ID} video { object-fit: cover; }
          #${ID} .tint { background: var(--canvas); }
        </style>
        <video muted loop autoplay playsinline></video>
        <div class="tint"></div>`;
      // Attached to <html>, so changes to the body do not disturb it.
      document.documentElement.appendChild(root);
    }

    root.querySelector(".tint").style.opacity = settings.opacity;

    const video = root.querySelector("video");
    if (video.getAttribute("src") === settings.src) return;

    // Anki rebuilds pages as you move around; carry on from the same moment.
    const key = "calm-background:" + settings.src;
    video.muted = true;
    video.onloadedmetadata = () => {
      const saved = Number(localStorage.getItem(key));
      if (saved > 0 && saved < video.duration) video.currentTime = saved;
      video.play().catch(() => {});
    };
    video.ontimeupdate = () => localStorage.setItem(key, video.currentTime);
    video.setAttribute("src", settings.src);
  },
};
