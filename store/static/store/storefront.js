const tools = document.querySelector(".catalogue-tools");
if (tools) {
  const menu = tools.querySelector(".filter-menu");
  const search = tools.querySelector("input[type=search]");
  const restoreSearch = () => {
    if (search.value === "") tools.requestSubmit();
  };
  search.addEventListener("search", restoreSearch);
  tools.querySelectorAll('input[type=radio], select').forEach((control) => {
    control.addEventListener("change", () => tools.requestSubmit());
  });
  document.addEventListener("click", (event) => {
    if (!menu.contains(event.target)) menu.open = false;
  });
  menu.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      menu.open = false;
      menu.querySelector("summary").focus();
    }
  });
}

const quantity = document.querySelector(".buy-row .quantity");
if (quantity) {
  const input = quantity.querySelector("input");
  const [minus, plus] = quantity.querySelectorAll("button");
  const maximum = Number(input.max);
  function update(value) {
    const count = Math.min(maximum, Math.max(1, Math.trunc(value) || 1));
    input.value = count;
    minus.disabled = count === 1;
    plus.disabled = count === maximum;
  }
  input.addEventListener("input", () => {
    if (input.value) update(input.valueAsNumber);
  });
  input.addEventListener("change", () => update(input.valueAsNumber));
  input.addEventListener("blur", () => update(input.valueAsNumber));
  quantity.addEventListener("click", (event) => {
    const step = event.target.dataset.step;
    if (step) update(Number(input.value) + Number(step));
  });
  update(input.valueAsNumber);
}

const offer = document.querySelector("#offer");
if (offer) {
  offer.showModal();
  offer.addEventListener("cancel", (event) => {
    event.preventDefault();
    offer.querySelector(".dismiss").click();
  });
  offer.addEventListener("click", (event) => {
    if (event.target === offer) offer.querySelector(".dismiss").click();
  });
}

document.querySelectorAll(".password button").forEach((button) => {
  const input = document.getElementById(button.getAttribute("aria-controls"));
  button.addEventListener("click", () => {
    const reveal = input.type === "password";
    input.type = reveal ? "text" : "password";
    button.setAttribute("aria-pressed", String(reveal));
    button.setAttribute("aria-label", reveal ? "Скриј лозинка" : "Прикажи лозинка");
  });
});

document.querySelector("[data-help]").addEventListener("click", () => {
  document.getElementById("help").showModal();
});
