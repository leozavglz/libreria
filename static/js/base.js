// static/js/base.js
console.log("¡JavaScript cargado!");

document.getElementById("anio").textContent = new Date().getFullYear();

// Marca como activo el enlace de la página actual
document.querySelectorAll(".navbar-nav .nav-link").forEach(function (enlace) {
  if (enlace.getAttribute("href") === window.location.pathname) {
    enlace.classList.add("active");
  }
});