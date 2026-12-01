(function () {
  var nav = document.getElementById('mainNav');
  function onScroll() { nav.classList.toggle('scrolled', window.scrollY > 40); }
  window.addEventListener('scroll', onScroll, { passive: true }); onScroll();

  // Hero loop: nodes placed on the ring; the active stage advances every 2.2s.
  var nodes = document.querySelectorAll('.node');
  if (!nodes.length) return;
  var stages = [
    ['Collection', 'Donation is registered against a verified donor.'],
    ['Testing', 'Results are recorded by qualified staff.'],
    ['Processing', 'Whole blood is separated into components.'],
    ['Storage', 'Each unit is logged with its location and expiry.'],
    ['Dispatch', 'Reserved units leave with a tracked movement.'],
    ['Receipt', 'The hospital confirms what arrived.']
  ];
  var run = document.querySelector('.ring-run'), C = 2 * Math.PI * 150;
  nodes.forEach(function (n, i) {
    var a = (i / nodes.length) * 2 * Math.PI - Math.PI / 2;
    n.setAttribute('transform', 'translate(' + (200 + 150 * Math.cos(a)) + ',' + (200 + 150 * Math.sin(a)) + ')');
  });
  var label = document.getElementById('loopLabel'), desc = document.getElementById('loopDesc');
  function show(i) {
    nodes.forEach(function (n, j) { n.classList.toggle('on', j <= i); });
    run.style.strokeDashoffset = C * (1 - i / nodes.length) - (i === nodes.length - 1 ? C / nodes.length : 0) * 0;
    label.textContent = stages[i][0]; desc.textContent = stages[i][1];
  }
  var i = 0; show(0);
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  setInterval(function () { i = (i + 1) % stages.length; show(i); }, 2200);
})();
