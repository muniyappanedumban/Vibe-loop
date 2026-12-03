/* Public Drop page: speed, quality and picture-in-picture buttons. Without this script the video still plays with the browser's own controls. */
(function () {
  var v = document.querySelector('video[data-player]'); if (!v) return;
  var bar = document.createElement('div'); bar.className = 'player-bar';
  function select(label, options, change) {
    var l = document.createElement('label'), s = document.createElement('select'); l.textContent = label + ' ';
    options.forEach(function (o) { var e = document.createElement('option'); e.value = o[0]; e.textContent = o[1]; s.appendChild(e); });
    s.addEventListener('change', function () { change(s.value); }); l.appendChild(s); bar.appendChild(l); return s;
  }
  var speed = select('Speed', [['0.5', '0.5×'], ['0.75', '0.75×'], ['1', 'Normal'], ['1.25', '1.25×'], ['1.5', '1.5×'], ['2', '2×']], function (x) { v.playbackRate = Number(x); });
  speed.value = '1';
  var first = v.getAttribute('src'), levels = (v.getAttribute('data-levels') || '').split(' ').filter(Boolean);
  if (levels.length && v.canPlayType('application/vnd.apple.mpegurl')) {
    var play = function (src) {      // the same moment, at the same speed, in the other quality
      var at = v.currentTime, on = !v.paused; v.src = src; v.load();
      v.addEventListener('loadedmetadata', function () { v.currentTime = at; v.playbackRate = Number(speed.value); if (on) v.play().catch(function () {}); }, { once: true });
    };
    var quality = select('Quality', [['', 'Original']].concat(levels.map(function (x) { return [x, x.split('/').pop().replace('.m3u8', 'p')]; })), function (x) { play(x || first); });
    v.addEventListener('error', function () { if (quality.value) { quality.value = ''; play(first); } });
  }
  if (document.pictureInPictureEnabled && v.requestPictureInPicture) {
    var b = document.createElement('button'); b.type = 'button'; b.textContent = 'Picture in picture'; bar.appendChild(b);
    b.addEventListener('click', function () { (document.pictureInPictureElement ? document.exitPictureInPicture() : v.requestPictureInPicture()).catch(function () {}); });
  }
  v.insertAdjacentElement('afterend', bar);
})();
