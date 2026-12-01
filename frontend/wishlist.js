const token = localStorage.getItem("token");
const btn = document.getElementById("register-btn");

function redirectIfUnauthorized(response) {
    if (!localStorage.getItem("token") || response?.status === 401) {
        localStorage.removeItem("token");
        window.location.href = "index.html";
        return true;
    }
    return false;
}
redirectIfUnauthorized();

function showRegistrationResult(data, photoError = null) {
    const message = document.getElementById("message");
    const resolution = data.unit_resolution;
    let notice = "등록했어요.";
    if (resolution?.inferred) {
        notice = resolution.resolved_unit === "inch"
            ? "inch로 추정되어 cm로 변환했어요."
            : "cm로 추정되어 저장했어요.";
    } else if (resolution?.resolved_unit === "inch") {
        notice = "inch 입력값을 cm로 변환해 저장했어요.";
    }
    message.textContent = notice;
    const notes = resolution?.notes ?? [];
    const lines = photoError === null
        ? notes
        : [`저장은 됐지만 사진 업로드에 실패했어요. (${photoError})`, ...notes];
    for (const text of lines) {
        const line = document.createElement("span");
        line.style.display = "block";
        line.textContent = text;
        message.appendChild(line);
    }
    setTimeout(() => {
        window.location.href = "main.html";
    }, photoError !== null || notes.length > 0 ? 3000 : 1500);
}

btn.addEventListener("click", async function () {
    if (btn.disabled || redirectIfUnauthorized()) return;
    const message = document.getElementById("message");
    const category = document.getElementById("category").value;
    if (!category) {
        message.textContent = "카테고리를 선택해주세요.";
        return;
    }

    btn.disabled = true;
    let saved = false;
    try {
        const body = {
            name: document.getElementById("name").value,
            category: category,
            input_unit: document.getElementById("unit-select").value
        };
        for (const field of ["total_length", "shoulder", "chest", "sleeve", "waist", "hip"]) {
            const value = document.getElementById(`${field}_cm`).value;
            if (value) body[`${field}_cm`] = Number(value);
        }
        const response = await fetch("/api/wishlists", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Authorization": `Bearer ${token}`
            },
            body: JSON.stringify(body)
        });
        if (redirectIfUnauthorized(response)) return;
        saved = response.ok;
        const data = await response.json();
        if (!response.ok) {
            message.textContent = typeof data.detail === "string"
                ? data.detail : "등록에 실패했습니다.";
            return;
        }

        let photoError = null;
        const photoInput = document.getElementById("photo");
        if (photoInput.files.length > 0) {
            try {
                const formData = new FormData();
                formData.append("file", photoInput.files[0]);
                const photoResponse = await fetch(`/api/wishlists/${data.id}/photo`, {
                    method: "POST",
                    headers: { "Authorization": `Bearer ${token}` },
                    body: formData
                });
                if (redirectIfUnauthorized(photoResponse)) return;
                if (!photoResponse.ok) {
                    const error = await photoResponse.json().catch(() => ({}));
                    photoError = typeof error.detail === "string"
                        ? error.detail : "사진 업로드 요청을 처리하지 못했습니다.";
                }
            } catch {
                photoError = "네트워크 연결을 확인해 주세요.";
            }
        }
        showRegistrationResult(data, photoError);
    } catch {
        if (saved) {
            message.textContent = "저장은 됐지만 응답을 확인하지 못했어요. 메인 화면에서 확인해 주세요.";
            setTimeout(() => { window.location.href = "main.html"; }, 3000);
        } else {
            message.textContent = "등록 요청을 처리하지 못했습니다. 네트워크 연결을 확인해 주세요.";
        }
    } finally {
        if (!saved) btn.disabled = false;
    }
});

document.getElementById("main-btn").addEventListener("click", function () {
    window.location.href = "main.html";
});
