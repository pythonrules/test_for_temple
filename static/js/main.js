(function () {
  var navbar = document.querySelector('.navbar');
  var onScroll = function () {
    if (window.scrollY > 24) {
      navbar && navbar.classList.add('is-scrolled');
    } else {
      navbar && navbar.classList.remove('is-scrolled');
    }
  };
  onScroll();
  window.addEventListener('scroll', onScroll, { passive: true });

  var toggle = document.querySelector('.nav-toggle');
  var drawer = document.querySelector('.mobile-drawer');
  var closeDrawer = document.querySelector('.close-drawer');
  if (toggle && drawer) {
    toggle.addEventListener('click', function () { drawer.classList.add('is-open'); });
  }
  if (closeDrawer && drawer) {
    closeDrawer.addEventListener('click', function () { drawer.classList.remove('is-open'); });
  }
  if (drawer) {
    drawer.querySelectorAll('a').forEach(function (a) {
      a.addEventListener('click', function () { drawer.classList.remove('is-open'); });
    });
  }

  var revealEls = document.querySelectorAll('.reveal');
  if ('IntersectionObserver' in window && revealEls.length) {
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-visible');
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.15 });
    revealEls.forEach(function (el) { observer.observe(el); });
  } else {
    revealEls.forEach(function (el) { el.classList.add('is-visible'); });
  }
})();
