const garmentsBtn = document.getElementById("btn-garments");
const wishlistBtn = document.getElementById("btn-wishlist");
const token = localStorage.getItem("token");

garmentsBtn.addEventListener("click", async function () {
    window.location.href = "garments.html";
});

wishlistBtn.addEventListener("click", () => {
    window.location.href = "wishlist.html";
});

function redirectIfUnauthorized(response) {
    if (!localStorage.getItem("token") || response?.status === 401) {
        localStorage.removeItem("token");
        window.location.href = "index.html";
        return true;
    }
    return false;
}
redirectIfUnauthorized();

async function loadList(url, selectId) {
    if (redirectIfUnauthorized()) return;
    const result = document.getElementById("result");
    try {
        const response = await fetch(url, {
            headers: { "Authorization": `Bearer ${token}` }
        });
        if (redirectIfUnauthorized(response)) return;
        const data = await response.json();
        if (!response.ok || !Array.isArray(data)) {
            result.textContent = typeof data.detail === "string"
                ? data.detail : "목록을 불러오지 못했습니다.";
            return;
        }
        const select = document.getElementById(selectId);
        select.replaceChildren();
        for (const item of data) {
            const option = document.createElement("option");
            option.value = item.id;
            option.textContent = item.name;
            select.appendChild(option);
        }
    } catch {
        result.textContent = "목록을 불러오지 못했습니다. 네트워크 연결을 확인해 주세요.";
    }
}
loadList("/api/garments", "garment-select");
loadList("/api/wishlists", "wishlist-select");

const compareBtn = document.getElementById("compare-btn");

function createPhotoCard(title, url) {
    const card = document.createElement("div");
    card.className = "photo-card";

    const caption = document.createElement("p");
    caption.textContent = title;

    const frame = document.createElement("div");
    frame.className = "photo-frame";

    if (url) {
        const img = document.createElement("img");
        img.src = url;
        img.alt = title;
        img.onerror = () => {
            frame.replaceChildren();
            frame.classList.add("photo-placeholder");
        };
        frame.appendChild(img);
    } else {
        frame.classList.add("photo-placeholder");
    }

    card.append(caption, frame);
    return card;
}

compareBtn.addEventListener("click", async function () {
    if (redirectIfUnauthorized()) return;
    const garmentId = document.getElementById("garment-select").value;
    const wishlistId = document.getElementById("wishlist-select").value;
    const result = document.getElementById("result");
    if (!garmentId || !wishlistId) {
        result.textContent = "옷장과 위시에 먼저 등록해 주세요.";
        return;
    }
    try {
        const response = await fetch(`/api/compare?garment_id=${garmentId}&wishlist_id=${wishlistId}`, {
            headers: { "Authorization": `Bearer ${token}` }
        });
        if (redirectIfUnauthorized(response)) return;
        const data = await response.json();
        if (!response.ok) {
            result.textContent = typeof data.detail === "string"
                ? data.detail : "비교할 옷과 위시 상품을 선택해 주세요.";
            return;
        }

        const photos = document.createElement("div");
        photos.className = "compare-photos";
        photos.append(
            createPhotoCard("내 옷", data.my_photo_url),
            createPhotoCard("위시 상품", data.wish_photo_url)
        );

        let html = "<table border='1'>";
        html += `<tr><td>항목</td><td>내 옷 (${data.unit})</td><td>위시 (${data.unit})</td><td>차이 (${data.unit}, 내 옷 기준)</td></tr>`;

        const fieldNames = {
            total_length: "총장",
            shoulder: "어깨너비",
            chest: "가슴 단면",
            sleeve: "소매 길이",
            waist: "허리 단면",
            hip: "엉덩이 단면"
        };

        for (const item of data.items) {
            if (!item.comparable) continue;

            const diffText = item.diff > 0 ? `+${item.diff}` : `${item.diff}`;
            const diffClass =
                item.diff > 0 ? "diff-positive" :
                item.diff < 0 ? "diff-negative" :
                "diff-zero";

            html += "<tr>";
            html += `<td>${fieldNames[item.field]}</td>`;
            html += `<td>${item.my_cloth}</td>`;
            html += `<td>${item.wish_cloth}</td>`;
            html += `<td class="${diffClass}">${diffText}</td>`;
            html += "</tr>";
        }

        html += "</table>";
        result.innerHTML = html;

        const notes = document.createElement("ul");
        for (const note of data.notes ?? []) {
            const li = document.createElement("li");
            li.textContent = note;
            notes.appendChild(li);
        }

        if (notes.children.length > 0) {
            result.appendChild(notes);
        }

        result.prepend(photos);
    } catch {
        result.textContent = "비교 요청을 처리하지 못했습니다. 네트워크 연결을 확인해 주세요.";
    }
});
