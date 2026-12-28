"use strict";
// A video plays where its picture is. Nothing is asked of YouTube until somebody presses play.
// Without JavaScript, or with a modified click, the picture stays an ordinary link.
let playingFilm = null;       // [player, the picture it replaced]: one video at a time, never two voices
for (const film of document.querySelectorAll("a.film[data-video]")) {
  film.addEventListener("click", (event) => {
    if (event.metaKey || event.ctrlKey || event.shiftKey) return;
    event.preventDefault();
    const player = document.createElement("iframe");
    player.className = "player";
    player.title = film.getAttribute("aria-label");
    player.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen";
    player.allowFullscreen = true;
    player.referrerPolicy = "strict-origin-when-cross-origin";      // YouTube will not play without knowing the site
    player.src = `https://www.youtube-nocookie.com/embed/${film.dataset.video}?autoplay=1&rel=0`;
    if (playingFilm) playingFilm[0].replaceWith(playingFilm[1]);
    playingFilm = [player, film];
    film.replaceWith(player);
    player.focus();
  });
}
