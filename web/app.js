const grid = document.querySelector("#video-grid");
const empty = document.querySelector("#empty-state");
const dialog = document.querySelector("#player");
const player = document.querySelector("#player-video");

function openVideo(video) {
  player.src = video;
  dialog.showModal();
  player.play().catch(() => {});
}

fetch("./videos.json")
  .then((response) => {
    if (!response.ok) throw new Error("Could not load videos");
    return response.json();
  })
  .then((videos) => {
    empty.hidden = videos.length !== 0;
    for (const video of videos) {
      const card = document.createElement("article");
      card.className = "card";
      card.tabIndex = 0;
      card.setAttribute("role", "button");

      if (video.poster) {
        const poster = document.createElement("img");
        poster.className = "poster";
        poster.src = video.poster;
        poster.alt = "";
        card.append(poster);
      } else {
        const fallback = document.createElement("div");
        fallback.className = "poster-fallback";
        fallback.textContent = "▶";
        card.append(fallback);
      }

      const copy = document.createElement("div");
      copy.className = "card-copy";
      const title = document.createElement("h2");
      title.textContent = video.title;
      const promise = document.createElement("p");
      promise.textContent = video.promise || video.format || "";
      copy.append(title, promise);
      card.append(copy);

      const play = () => openVideo(video.video);
      card.addEventListener("click", play);
      card.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          play();
        }
      });
      grid.append(card);
    }
  })
  .catch((error) => {
    empty.hidden = false;
    empty.textContent = error.message;
  });

document.querySelector("#close-player").addEventListener("click", () => dialog.close());
dialog.addEventListener("close", () => {
  player.pause();
  player.removeAttribute("src");
  player.load();
});
