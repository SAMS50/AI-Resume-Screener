// Without JavaScript the links simply stay visible on small screens.
const siteHeader = document.querySelector(".site-header");
const menuButton = document.getElementById("menu-button");

function setMenuOpen(isOpen) {
  siteHeader.classList.toggle("menu-open", isOpen);
  menuButton.setAttribute("aria-expanded", String(isOpen));
}

siteHeader.classList.add("has-menu");
menuButton.addEventListener("click", () => {
  setMenuOpen(menuButton.getAttribute("aria-expanded") !== "true");
});
siteHeader.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && siteHeader.classList.contains("menu-open")) {
    setMenuOpen(false);
    menuButton.focus();
  }
});
