const JWT_ACCESS_KEY = "jwt_access_token";
const JWT_REFRESH_KEY = "jwt_refresh_token";

function clearJwtTokens() {
    sessionStorage.removeItem(JWT_ACCESS_KEY);
    sessionStorage.removeItem(JWT_REFRESH_KEY);
}

document.querySelectorAll(".js-session-logout").forEach((form) => {
    form.addEventListener("submit", clearJwtTokens);
});

document.addEventListener("DOMContentLoaded", () => {
    const loginForm = document.getElementById("jwt-login-form");
    if (!loginForm) return;

    const status = document.getElementById("jwt-status");
    const meButton = document.getElementById("jwt-me-button");
    const meResult = document.getElementById("jwt-me-result");

    loginForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        status.className = "alert alert-info mt-3";
        status.textContent = "Отримання токенів...";

        const formData = new FormData(loginForm);
        try {
            const response = await fetch("/api/auth/login/", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": formData.get("csrfmiddlewaretoken"),
                },
                body: JSON.stringify({
                    username: formData.get("username"),
                    password: formData.get("password"),
                }),
            });
            const data = await response.json();

            if (!response.ok) {
                clearJwtTokens();
                status.className = "alert alert-danger mt-3";
                status.textContent = data.detail || "Помилка входу";
                meButton.classList.add("d-none");
                meResult.classList.add("d-none");
                return;
            }

            sessionStorage.setItem(JWT_ACCESS_KEY, data.access);
            sessionStorage.setItem(JWT_REFRESH_KEY, data.refresh);

            status.className = "alert alert-success mt-3";
            status.textContent =
                "Access і refresh токени збережені в sessionStorage поточної вкладки.";
            meButton.classList.remove("d-none");
            meResult.classList.add("d-none");
            loginForm.reset();
        } catch (error) {
            status.className = "alert alert-danger mt-3";
            status.textContent = "Не вдалося виконати запит до API.";
        }
    });

    meButton.addEventListener("click", async () => {
        const accessToken = sessionStorage.getItem(JWT_ACCESS_KEY);
        if (!accessToken) {
            meResult.textContent = "Access-токен відсутній.";
            meResult.classList.remove("d-none");
            return;
        }

        const response = await fetch("/api/auth/me/", {
            headers: {
                "Authorization": `Bearer ${accessToken}`,
            },
        });
        const data = await response.json();
        meResult.textContent = JSON.stringify(data, null, 2);
        meResult.classList.remove("d-none");
    });
});
