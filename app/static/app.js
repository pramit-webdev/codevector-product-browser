const grid = document.querySelector("#product-grid");
const loadMore = document.querySelector("#load-more");
const status = document.querySelector("#result-status");
const emptyState = document.querySelector("#empty-state");
const errorState = document.querySelector("#error-state");
const errorMessage = document.querySelector("#error-message");
const retryButton = document.querySelector("#retry-button");
const filters = [...document.querySelectorAll(".filter")];

let category = "";
let cursor = null;
let loaded = 0;
let loading = false;

const escapeHtml = (value) => {
  const node = document.createElement("span");
  node.textContent = value;
  return node.innerHTML;
};

const money = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
});

function showSkeletons() {
  grid.innerHTML = Array.from({ length: 8 }, () => '<div class="skeleton"></div>').join("");
}

function productCard(product) {
  const date = new Date(product.created_at).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
  return `
    <article class="product-card">
      <div class="card-top">
        <span class="category">${escapeHtml(product.category)}</span>
        <span class="date">${date}</span>
      </div>
      <h3>${escapeHtml(product.name)}</h3>
      <p class="product-id">ID / ${product.id.slice(0, 8).toUpperCase()}</p>
      <div class="card-bottom">
        <span class="price">${money.format(Number(product.price))}</span>
        <span class="arrow" aria-hidden="true">↗</span>
      </div>
    </article>`;
}

async function fetchProducts(reset = false) {
  if (loading) return;
  loading = true;
  errorState.classList.add("hidden");
  emptyState.classList.add("hidden");

  if (reset) {
    cursor = null;
    loaded = 0;
    showSkeletons();
    loadMore.classList.add("hidden");
    status.textContent = "Loading catalogue…";
  } else {
    loadMore.disabled = true;
    loadMore.firstElementChild.textContent = "Loading…";
  }

  const params = new URLSearchParams({ limit: "20" });
  if (category) params.set("category", category);
  if (cursor) params.set("cursor", cursor);

  try {
    const response = await fetch(`/products?${params}`);
    if (!response.ok) throw new Error(`Request failed with status ${response.status}`);
    const data = await response.json();

    if (reset) grid.innerHTML = "";
    grid.insertAdjacentHTML("beforeend", data.items.map(productCard).join(""));
    loaded += data.items.length;
    cursor = data.next_cursor;

    status.textContent = `${loaded} product${loaded === 1 ? "" : "s"} loaded`;
    emptyState.classList.toggle("hidden", loaded !== 0);
    loadMore.classList.toggle("hidden", !data.has_more);
  } catch (error) {
    if (reset) grid.innerHTML = "";
    errorMessage.textContent = error.message;
    errorState.classList.remove("hidden");
    status.textContent = "Could not load products";
  } finally {
    loading = false;
    loadMore.disabled = false;
    loadMore.firstElementChild.textContent = "Load more products";
  }
}

filters.forEach((button) => {
  button.addEventListener("click", () => {
    filters.forEach((item) => item.classList.remove("active"));
    button.classList.add("active");
    category = button.dataset.category;
    fetchProducts(true);
  });
});

loadMore.addEventListener("click", () => fetchProducts(false));
retryButton.addEventListener("click", () => fetchProducts(true));
fetchProducts(true);

