(function () {
  var nav = document.getElementById('mainNav');
  function onScroll() {
    if (nav) nav.classList.toggle('scrolled', window.scrollY > 40);
  }
  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();

  var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Advance the blood journey animation automatically unless reduced motion is requested.
  var nodes = document.querySelectorAll('.node');
  if (nodes.length) {
    var stages = [
      ['Collection', 'Donation is registered against a verified donor.'],
      ['Testing', 'Results are recorded by qualified staff.'],
      ['Processing', 'Whole blood is separated into components.'],
      ['Storage', 'Each unit is logged with its location and expiry.'],
      ['Dispatch', 'Reserved units leave with a tracked movement.'],
      ['Receipt', 'The hospital confirms what arrived.']
    ];
    var run = document.querySelector('.ring-run');
    var circumference = 2 * Math.PI * 150;
    nodes.forEach(function (node, index) {
      var angle = (index / nodes.length) * 2 * Math.PI - Math.PI / 2;
      node.setAttribute('transform', 'translate(' + (200 + 150 * Math.cos(angle)) + ',' + (200 + 150 * Math.sin(angle)) + ')');
    });
    var label = document.getElementById('loopLabel');
    var description = document.getElementById('loopDesc');
    function showStage(index) {
      nodes.forEach(function (node, nodeIndex) { node.classList.toggle('on', nodeIndex <= index); });
      if (run) run.style.strokeDashoffset = circumference * (1 - index / nodes.length);
      if (label) label.textContent = stages[index][0];
      if (description) description.textContent = stages[index][1];
    }
    showStage(0);
    if (!reduceMotion) {
      var stageIndex = 0;
      window.setInterval(function () {
        stageIndex = (stageIndex + 1) % stages.length;
        showStage(stageIndex);
      }, 2200);
    }
  }

  // Reveal cards as they enter view.
  var revealItems = document.querySelectorAll('.bl-feature.bl-3d-card, .bl-role.bl-3d-card, .bl-steps li');
  if ('IntersectionObserver' in window && revealItems.length) {
    document.body.classList.add('bl-motion-ready');
    var revealObserver = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        var index = Array.prototype.indexOf.call(revealItems, entry.target);
        entry.target.style.setProperty('--bl-reveal-delay', (index % 6) * 75 + 'ms');
        entry.target.classList.add('bl-visible');
        revealObserver.unobserve(entry.target);
      });
    }, { threshold: 0.12 });
    revealItems.forEach(function (item) { revealObserver.observe(item); });
  }

  if (reduceMotion || !window.matchMedia || !window.matchMedia('(hover: hover) and (pointer: fine)').matches) return;

  // Pointer-reactive 3D tilt for cards throughout the website.
  document.querySelectorAll('.bl-3d-card, .bl-stat-card, .bl-card, .card').forEach(function (card) {
    card.addEventListener('pointermove', function (event) {
      var rect = card.getBoundingClientRect();
      var x = (event.clientX - rect.left) / rect.width;
      var y = (event.clientY - rect.top) / rect.height;
      card.style.setProperty('--pointer-tilt-x', ((x - 0.5) * 9).toFixed(2) + 'deg');
      card.style.setProperty('--pointer-tilt-y', ((0.5 - y) * 8).toFixed(2) + 'deg');
      card.classList.add('bl-pointer-tilt');
    });
    card.addEventListener('pointerleave', function () {
      card.classList.remove('bl-pointer-tilt');
      card.style.removeProperty('--pointer-tilt-x');
      card.style.removeProperty('--pointer-tilt-y');
    });
  });

  // The homepage blood-bag scene and red-cell field follow the pointer with layered depth.
  var hero = document.querySelector('.bl-hero');
  if (hero) {
    var scene = hero.querySelector('.bl-3d-scene');
    var field = hero.querySelector('.bl-cell-field');
    hero.addEventListener('pointermove', function (event) {
      var rect = hero.getBoundingClientRect();
      var px = (event.clientX - rect.left) / rect.width - 0.5;
      var py = (event.clientY - rect.top) / rect.height - 0.5;
      if (scene) scene.style.transform = 'translate3d(' + (px * 12).toFixed(1) + 'px,' + (py * 10).toFixed(1) + 'px,0) rotateY(' + (px * 5).toFixed(1) + 'deg) rotateX(' + (-py * 4).toFixed(1) + 'deg)';
      if (field) field.style.transform = 'translate3d(' + (-px * 12).toFixed(1) + 'px,' + (-py * 9).toFixed(1) + 'px,0)';
    });
    hero.addEventListener('pointerleave', function () {
      if (scene) scene.style.removeProperty('transform');
      if (field) field.style.removeProperty('transform');
    });
  }
})();
