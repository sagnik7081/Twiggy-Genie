
"use strict";

/* =========================================
   TWIGGY GENIE - FRONTEND INTERACTIONS
========================================= */

document.addEventListener("DOMContentLoaded", () => {
    const messageInput = document.getElementById("messageInput");
    const chatForm = document.getElementById("chatForm");
    const newChatBtn = document.getElementById("newChatBtn");
    const suggestionCards = document.querySelectorAll("[data-prompt]");
    const toast = document.getElementById("toast");
    const mobileCartBtn = document.getElementById("mobileCartBtn");
    const cartPanel = document.getElementById("cartPanel");

    let toastTimer = null;

    function showToast(message) {
        if (!toast) return;

        toast.textContent = message;
        toast.classList.add("show");

        window.clearTimeout(toastTimer);

        toastTimer = window.setTimeout(() => {
            toast.classList.remove("show");
        }, 2800);
    }

    function resizeTextarea() {
        if (!messageInput) return;

        messageInput.style.height = "auto";
        messageInput.style.height =
            `${Math.min(messageInput.scrollHeight, 140)}px`;
    }

    function fillMessage(message) {
        if (!messageInput) return;

        messageInput.value = message;
        resizeTextarea();
        messageInput.focus();
    }

    // Suggestion cards populate the message composer.
    suggestionCards.forEach((card) => {
        card.addEventListener("click", () => {
            const prompt = card.dataset.prompt;

            if (prompt) {
                fillMessage(prompt);
            }
        });
    });

    // Automatically grow the textarea as the user types.
    if (messageInput) {
        messageInput.addEventListener("input", resizeTextarea);

        messageInput.addEventListener("keydown", (event) => {
            if (
                event.key === "Enter" &&
                !event.shiftKey &&
                !event.isComposing
            ) {
                event.preventDefault();

                chatForm?.requestSubmit();
            }
        });
    }

    // New conversation UI reset.
    // Dispatch new-chat action to the authenticated chat controller.
    if (newChatBtn) {
        newChatBtn.addEventListener("click", () => {
            document.dispatchEvent(
                new CustomEvent("twiggy:new-chat")
            );
        });
    }

    // Mobile cart panel.
    if (mobileCartBtn && cartPanel) {
        mobileCartBtn.addEventListener("click", () => {
            cartPanel.classList.toggle("is-open");
        });
    }

    // Close mobile cart when clicking outside it.
    document.addEventListener("click", (event) => {
        if (!cartPanel || !cartPanel.classList.contains("is-open")) {
            return;
        }

        const clickedInsideCart = cartPanel.contains(event.target);
        const clickedCartButton = mobileCartBtn?.contains(event.target);

        if (!clickedInsideCart && !clickedCartButton) {
            cartPanel.classList.remove("is-open");
        }
    });

});



/* =========================================
   TWIGGY GENIE - AUTHENTICATION INTEGRATION
========================================= */

document.addEventListener("DOMContentLoaded", () => {

    const authOverlay = document.getElementById("authOverlay");
    const authTabs = document.querySelectorAll("[data-auth-mode]");

    const loginForm = document.getElementById("loginForm");
    const registerForm = document.getElementById("registerForm");
    const demoForm = document.getElementById("demoForm");

    const authError = document.getElementById("authError");

    const TOKEN_KEY = "twiggy_access_token";
    const CONVERSATION_KEY = "twiggy_conversation_id";

    const API_BASE = "";


    /* =========================================
       API HELPER
    ========================================= */

    async function apiRequest(path, options = {}) {

        const headers = {
            Accept: "application/json",
            ...options.headers,
        };

        if (options.body) {
            headers["Content-Type"] = "application/json";
        }

        if (options.token) {
            headers.Authorization = `Bearer ${options.token}`;
        }

        const response = await fetch(`${API_BASE}${path}`, {
            method: options.method || "GET",
            headers,
            body: options.body
                ? JSON.stringify(options.body)
                : undefined,
        });

        const data = await response.json().catch(() => ({}));

        if (!response.ok) {
            const detail = data.detail;

            let errorMessage = "Something went wrong.";

            if (typeof detail === "string") {
                errorMessage = detail;
            } else if (Array.isArray(detail)) {
                errorMessage = detail
                    .map(item => item.msg || "Invalid input")
                    .join(", ");
            }

            throw new Error(
                errorMessage || `Request failed: ${response.status}`
            );
        }

        return data;
    }


    /* =========================================
       ERROR HANDLING
    ========================================= */

    function showAuthError(message) {

        if (!authError) return;

        authError.textContent = message;
        authError.classList.add("show");
    }


    function clearAuthError() {

        if (!authError) return;

        authError.textContent = "";
        authError.classList.remove("show");
    }


    /* =========================================
       FORM LOADING STATE
    ========================================= */

    function setFormLoading(form, loading, originalText) {

        const button = form.querySelector(
            'button[type="submit"]'
        );

        if (!button) return;

        if (loading) {
            button.disabled = true;
            button.textContent = "Please wait...";
        } else {
            button.disabled = false;
            button.innerHTML = originalText;
        }
    }


    /* =========================================
       AUTHENTICATION TAB SWITCHING
    ========================================= */

    const authForms = {
        login: loginForm,
        register: registerForm,
        demo: demoForm,
    };


    function switchAuthMode(mode) {

        clearAuthError();

        authTabs.forEach(tab => {

            const active = tab.dataset.authMode === mode;

            tab.classList.toggle("active", active);

        });

        Object.entries(authForms).forEach(([name, form]) => {

            if (form) {
                form.hidden = name !== mode;
            }

        });
    }


    authTabs.forEach(tab => {

        tab.addEventListener("click", () => {

            switchAuthMode(tab.dataset.authMode);

        });

    });


    /* =========================================
       SESSION INITIALIZATION
    ========================================= */

    function createConversationId() {

        if (crypto.randomUUID) {
            return crypto.randomUUID();
        }

        return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(
            /[xy]/g,
            character => {

                const random = Math.random() * 16 | 0;

                const value = character === "x"
                    ? random
                    : (random & 0x3 | 0x8);

                return value.toString(16);

            }
        );
    }


    function applyAuthenticatedSession(user) {

        // Maintain a conversation ID for this authenticated session.
        if (!sessionStorage.getItem(CONVERSATION_KEY)) {

            sessionStorage.setItem(
                CONVERSATION_KEY,
                createConversationId()
            );

        }

        // Hide authentication interface.
        authOverlay.hidden = true;

        // Update connection indicator.
        const connectionStatus = document.getElementById(
            "connectionStatus"
        );

        const statusDot = document.querySelector(".status-dot");

        if (connectionStatus) {
            connectionStatus.textContent = `Connected · ${user.city}`;
        }

        if (statusDot) {
            statusDot.style.background = "#2eaa68";
        }

        // Update sidebar user details.
        const userName = document.querySelector(
            ".user-details strong"
        );

        const userStatus = document.querySelector(
            ".user-details span"
        );

        if (userName) {
            userName.textContent =
                user.full_name || user.email || "Demo user";
        }

        if (userStatus) {
            userStatus.textContent =
                `${user.city} · ${user.diet}`;
        }

        // Prepare the welcome screen for the authenticated user.
        const welcomeDescription = document.querySelector(
            ".welcome-description"
        );

        if (welcomeDescription) {
            welcomeDescription.textContent =
                `Welcome to Twiggy Genie! Discover restaurants, ` +
                `explore menus and order food in ${user.city}.`;
        }

        // Load the authenticated user's current cart.
        void loadCart({ silent: true });

        console.log("Twiggy authenticated session initialized.");
    }


    /* =========================================
       COMPLETE LOGIN / DEMO AUTHENTICATION
    ========================================= */

    async function startSession(token, user = null) {

        if (!token) {
            throw new Error("The authentication token was not returned.");
        }

        // Fetch the authenticated profile when not included in response.
        if (!user) {

            user = await apiRequest("/api/auth/me", {
                token,
            });

        }

        // Store the token only for the current browser tab session.
        sessionStorage.setItem(TOKEN_KEY, token);

        applyAuthenticatedSession(user);

        clearAuthError();
    }


    /* =========================================
       LOGIN
    ========================================= */

    if (loginForm) {

        loginForm.addEventListener("submit", async event => {

            event.preventDefault();
            clearAuthError();

            const originalText = "Sign in →";

            try {

                setFormLoading(loginForm, true, originalText);

                const email = document.getElementById(
                    "loginEmail"
                ).value.trim();

                const password = document.getElementById(
                    "loginPassword"
                ).value;

                const result = await apiRequest(
                    "/api/auth/login",
                    {
                        method: "POST",
                        body: {
                            email,
                            password,
                        },
                    }
                );

                sessionStorage.removeItem(CONVERSATION_KEY);

                await startSession(
                    result.access_token,
                    result.user
                );

                loginForm.reset();

            } catch (error) {

                showAuthError(error.message);

            } finally {

                setFormLoading(loginForm, false, originalText);

            }

        });

    }


    /* =========================================
       REGISTER
    ========================================= */

    if (registerForm) {

        registerForm.addEventListener("submit", async event => {

            event.preventDefault();
            clearAuthError();

            const originalText = "Create account →";

            try {

                setFormLoading(registerForm, true, originalText);

                const fullName = document.getElementById(
                    "registerName"
                ).value.trim();

                const email = document.getElementById(
                    "registerEmail"
                ).value.trim();

                const password = document.getElementById(
                    "registerPassword"
                ).value;

                const city = document.getElementById(
                    "registerCity"
                ).value;

                const diet = document.getElementById(
                    "registerDiet"
                ).value;

                const allergens = document.getElementById(
                    "registerAllergens"
                ).value
                    .split(",")
                    .map(item => item.trim().toLowerCase())
                    .filter(Boolean);

                const budget = Number(
                    document.getElementById(
                        "registerBudget"
                    ).value
                );

                const deliveryAddress = document.getElementById(
                    "registerAddress"
                ).value.trim();

                const body = {
                    email,
                    password,
                    city,
                    diet,
                    allergens,
                    default_budget: budget,
                };

                if (fullName) {
                    body.full_name = fullName;
                }

                if (deliveryAddress) {
                    body.delivery_address = deliveryAddress;
                }

                const result = await apiRequest(
                    "/api/auth/register",
                    {
                        method: "POST",
                        body,
                    }
                );

                sessionStorage.removeItem(CONVERSATION_KEY);

                await startSession(
                    result.access_token,
                    result.user
                );

                registerForm.reset();

            } catch (error) {

                showAuthError(error.message);

            } finally {

                setFormLoading(
                    registerForm,
                    false,
                    originalText
                );

            }

        });

    }


    /* =========================================
       EVALUATION / DEMO SESSION
    ========================================= */

    if (demoForm) {

        demoForm.addEventListener("submit", async event => {

            event.preventDefault();
            clearAuthError();

            const originalText = "Continue with demo →";

            try {

                setFormLoading(demoForm, true, originalText);

                const city = document.getElementById(
                    "demoCity"
                ).value;

                const diet = document.getElementById(
                    "demoDiet"
                ).value;

                const allergens = document.getElementById(
                    "demoAllergens"
                ).value
                    .split(",")
                    .map(item => item.trim().toLowerCase())
                    .filter(Boolean);

                const budget = Number(
                    document.getElementById(
                        "demoBudget"
                    ).value
                );

                const result = await apiRequest(
                    "/api/eval/token",
                    {
                        method: "POST",
                        body: {
                            city,
                            diet,
                            allergens,
                            budget,
                        },
                    }
                );

                sessionStorage.removeItem(CONVERSATION_KEY);

                await startSession(result.token);

                demoForm.reset();

            } catch (error) {

                showAuthError(error.message);

            } finally {

                setFormLoading(
                    demoForm,
                    false,
                    originalText
                );

            }

        });

    }


    /* =========================================
       RESTORE EXISTING TAB SESSION
    ========================================= */

    async function restoreSession() {

        const existingToken = sessionStorage.getItem(TOKEN_KEY);

        if (!existingToken) {

            authOverlay.hidden = false;

            switchAuthMode("login");

            return;
        }

        try {

            const user = await apiRequest(
                "/api/auth/me",
                {
                    token: existingToken,
                }
            );

            applyAuthenticatedSession(user);

        } catch (error) {

            console.warn(
                "Existing authentication session is invalid."
            );

            sessionStorage.removeItem(TOKEN_KEY);
            sessionStorage.removeItem(CONVERSATION_KEY);

            authOverlay.hidden = false;

            switchAuthMode("login");

            showAuthError(
                "Your session has expired. Please sign in again."
            );

        }

    }



    /* =========================================
       GENIE CHAT API INTEGRATION
    ========================================= */

    const chatForm = document.getElementById("chatForm");
    const messageInput = document.getElementById("messageInput");
    const messagesContainer = document.getElementById("messagesContainer");
    const welcomeScreen = document.getElementById("welcomeScreen");
    const chatStage = document.getElementById("chatStage");
    const sendButton = document.getElementById("sendButton");

    let isSendingMessage = false;


    /* =========================================
       CHAT UI HELPERS
    ========================================= */

    function scrollChatToBottom() {
        if (!chatStage) return;

        chatStage.scrollTo({
            top: chatStage.scrollHeight,
            behavior: "smooth",
        });
    }


    function showWelcomeScreen() {
        if (welcomeScreen) {
            welcomeScreen.hidden = false;
        }

        if (chatStage) {
            chatStage.classList.remove("has-messages");
        }
    }


    function hideWelcomeScreen() {
        if (welcomeScreen) {
            welcomeScreen.hidden = true;
        }

        if (chatStage) {
            chatStage.classList.add("has-messages");
        }
    }
    /* =========================================
    SAFE MARKDOWN RENDERER
    ========================================= */

    function appendInlineMarkdown(parent, text) {
        const pattern =
            /(\*\*[^*]+\*\*|__[^_]+__|`[^`]+`|\*[^*\n]+\*|_[^_\n]+_)/g;

        let lastIndex = 0;
        let match;

        while ((match = pattern.exec(text)) !== null) {
            if (match.index > lastIndex) {
                parent.appendChild(
                    document.createTextNode(
                        text.slice(lastIndex, match.index)
                    )
                );
            }

            const token = match[0];
            const element = document.createElement(
                token.startsWith("**") || token.startsWith("__")
                    ? "strong"
                    : token.startsWith("`")
                        ? "code"
                        : "em"
            );

            if (
                token.startsWith("**") ||
                token.startsWith("__")
            ) {
                element.textContent = token.slice(2, -2);
            } else if (token.startsWith("`")) {
                element.textContent = token.slice(1, -1);
            } else {
                element.textContent = token.slice(1, -1);
            }

            parent.appendChild(element);
            lastIndex = pattern.lastIndex;
        }

        if (lastIndex < text.length) {
            parent.appendChild(
                document.createTextNode(text.slice(lastIndex))
            );
        }
    }


    function renderMarkdown(container, markdown) {
        const lines = String(markdown ?? "")
            .replace(/\r\n?/g, "\n")
            .split("\n");

        let index = 0;

        function isTableRow(line) {
            return line.trim().includes("|");
        }

        function getTableCells(line) {
            let value = line.trim();

            if (value.startsWith("|")) {
                value = value.slice(1);
            }

            if (value.endsWith("|")) {
                value = value.slice(0, -1);
            }

            return value.split("|").map(cell => cell.trim());
        }

        function isTableSeparator(line) {
            if (!isTableRow(line)) return false;

            const cells = getTableCells(line);

            return cells.length > 0 && cells.every(
                cell => /^:?-{3,}:?$/.test(cell)
            );
        }

        function appendTable(headerLine, rows) {
            const wrapper = document.createElement("div");
            wrapper.className = "markdown-table-wrap";

            const table = document.createElement("table");
            table.className = "markdown-table";

            const thead = document.createElement("thead");
            const headerRow = document.createElement("tr");

            getTableCells(headerLine).forEach(text => {
                const th = document.createElement("th");
                appendInlineMarkdown(th, text);
                headerRow.appendChild(th);
            });

            thead.appendChild(headerRow);
            table.appendChild(thead);

            const tbody = document.createElement("tbody");

            rows.forEach(row => {
                const tr = document.createElement("tr");

                getTableCells(row).forEach(text => {
                    const td = document.createElement("td");
                    appendInlineMarkdown(td, text);
                    tr.appendChild(td);
                });

                tbody.appendChild(tr);
            });

            table.appendChild(tbody);
            wrapper.appendChild(table);
            container.appendChild(wrapper);
        }


        while (index < lines.length) {
            const line = lines[index];
            const trimmed = line.trim();

            // Ignore empty lines.
            if (!trimmed) {
                index++;
                continue;
            }

            // Fenced code blocks.
            if (trimmed.startsWith("```")) {
                index++;

                const codeLines = [];

                while (
                    index < lines.length &&
                    !lines[index].trim().startsWith("```")
                ) {
                    codeLines.push(lines[index]);
                    index++;
                }

                if (index < lines.length) {
                    index++;
                }

                const pre = document.createElement("pre");
                const code = document.createElement("code");

                code.textContent = codeLines.join("\n");
                pre.appendChild(code);
                container.appendChild(pre);

                continue;
            }

            // Markdown tables.
            if (
                index + 1 < lines.length &&
                isTableRow(line) &&
                isTableSeparator(lines[index + 1])
            ) {
                const header = line;
                index += 2;

                const rows = [];

                while (
                    index < lines.length &&
                    isTableRow(lines[index]) &&
                    !isTableSeparator(lines[index])
                ) {
                    rows.push(lines[index]);
                    index++;
                }

                appendTable(header, rows);
                continue;
            }

            // Headings.
            const headingMatch = trimmed.match(/^(#{1,3})\s+(.+)$/);

            if (headingMatch) {
                const heading = document.createElement(
                    `h${headingMatch[1].length}`
                );

                appendInlineMarkdown(
                    heading,
                    headingMatch[2]
                );

                container.appendChild(heading);
                index++;
                continue;
            }

            // Horizontal separators.
            if (/^(-{3,}|\*{3,}|_{3,})$/.test(trimmed)) {
                container.appendChild(
                    document.createElement("hr")
                );

                index++;
                continue;
            }

            // Unordered and ordered lists.
            const unorderedMatch = trimmed.match(/^[-*]\s+(.+)$/);
            const orderedMatch = trimmed.match(/^\d+[.)]\s+(.+)$/);

            if (unorderedMatch || orderedMatch) {
                const isOrdered = Boolean(orderedMatch);

                const list = document.createElement(
                    isOrdered ? "ol" : "ul"
                );

                while (index < lines.length) {
                    const current = lines[index].trim();

                    const match = isOrdered
                        ? current.match(/^\d+[.)]\s+(.+)$/)
                        : current.match(/^[-*]\s+(.+)$/);

                    if (!match) break;

                    const li = document.createElement("li");

                    appendInlineMarkdown(li, match[1]);
                    list.appendChild(li);

                    index++;
                }

                container.appendChild(list);
                continue;
            }

            // Blockquotes.
            const quoteMatch = trimmed.match(/^>\s?(.*)$/);

            if (quoteMatch) {
                const quote = document.createElement("blockquote");

                appendInlineMarkdown(quote, quoteMatch[1]);
                container.appendChild(quote);

                index++;
                continue;
            }

            // Regular paragraphs.
            const paragraphLines = [trimmed];
            index++;

            while (
                index < lines.length &&
                lines[index].trim() &&
                !lines[index].trim().startsWith("```") &&
                !/^(#{1,3})\s+/.test(lines[index].trim()) &&
                !/^[-*]\s+/.test(lines[index].trim()) &&
                !/^\d+[.)]\s+/.test(lines[index].trim()) &&
                !/^>\s?/.test(lines[index].trim()) &&
                !/^(-{3,}|\*{3,}|_{3,})$/.test(lines[index].trim()) &&
                !(
                    index + 1 < lines.length &&
                    isTableRow(lines[index]) &&
                    isTableSeparator(lines[index + 1])
                )
            ) {
                paragraphLines.push(lines[index].trim());
                index++;
            }

            const paragraph = document.createElement("p");

            appendInlineMarkdown(
                paragraph,
                paragraphLines.join(" ")
            );

            container.appendChild(paragraph);
        }
    }



    function appendChatMessage(role, content) {
        if (!messagesContainer) return;

        const article = document.createElement("article");
        article.className = `chat-message ${role}`;

        const author = document.createElement("div");
        author.className = "message-author";
        author.textContent =
            role === "user" ? "You" : "Twiggy Genie";

        const bubble = document.createElement("div");
        bubble.className = "message-bubble";

        // Render Markdown safely without inserting raw HTML.
        renderMarkdown(bubble, String(content ?? ""));

        article.append(author, bubble);
        messagesContainer.appendChild(article);

        scrollChatToBottom();

        return article;
    }


    function showTypingIndicator() {
        if (!messagesContainer) return null;

        const indicator = document.createElement("div");
        indicator.className = "typing-indicator";
        indicator.textContent = "Twiggy Genie is thinking...";

        messagesContainer.appendChild(indicator);
        scrollChatToBottom();

        return indicator;
    }


    function displayValue(value) {
        if (typeof value === "string") {
            return value;
        }

        try {
            return JSON.stringify(value ?? {}, null, 2);
        } catch {
            return String(value);
        }
    }


    /* =========================================
       DISPLAY MCP TOOL EVENTS
    ========================================= */

    function renderToolEvents(events, article) {
        if (!Array.isArray(events) || events.length === 0) {
            return;
        }

        const activity = document.createElement("details");
        activity.className = "tool-activity";

        const summary = document.createElement("summary");
        summary.textContent = `Tools used (${events.length})`;

        const eventList = document.createElement("div");
        eventList.className = "tool-event-list";

        events.forEach(event => {
            const card = document.createElement("div");
            card.className = "tool-event";

            const header = document.createElement("div");
            header.className = "tool-event-header";

            const name = document.createElement("span");
            name.className = "tool-event-name";
            name.textContent = event.name || "Unknown tool";

            const status = document.createElement("span");
            status.className = "tool-event-status";

            const completed =
                String(event.status).toLowerCase() === "completed";

            status.classList.add(completed ? "completed" : "failed");

            status.textContent = completed
                ? "✓ Completed"
                : `⚠ ${event.status || "Unknown"}`;

            header.append(name, status);

            const details = document.createElement("pre");

            details.textContent =
                `Arguments:\n${displayValue(event.arguments)}\n\n` +
                `Result:\n${displayValue(event.result)}`;

            card.append(header, details);
            eventList.appendChild(card);
        });

        activity.append(summary, eventList);
        article.appendChild(activity);

        scrollChatToBottom();
    }


    /* =========================================
       DISPLAY PENDING ORDER APPROVAL
    ========================================= */

    function renderApprovalNotice(approval, article) {
        if (!approval || !article) return;

        const notice = document.createElement("div");
        notice.className = "approval-notice";

        const snapshot = approval.preview_snapshot || {};

        const heading = document.createElement("strong");
        heading.textContent = "Order preview created";

        const description = document.createElement("p");

        const amount = Number(snapshot.total_amount || 0);
        const amountText = Number.isFinite(amount)
            ? `₹${amount.toFixed(2)}`
            : "See order summary";

        description.textContent =
            `Approval status: ${approval.status || "Pending"}. ` +
            `Order total: ${amountText}. ` +
            "No order has been placed.";

        notice.append(heading, description);
        article.appendChild(notice);

        // Keep the pending approval available for the upcoming
        // explicit approval interface.
        sessionStorage.setItem(
            "twiggy_pending_approval",
            JSON.stringify(approval)
        );
    }


    /* =========================================
       SEND MESSAGE TO GENIE
    ========================================= */

    async function sendGenieMessage(message) {

        const token = sessionStorage.getItem(TOKEN_KEY);

        if (!token) {
            authOverlay.hidden = false;
            switchAuthMode("login");
            throw new Error("Please authenticate before chatting.");
        }

        let conversationId =
            sessionStorage.getItem(CONVERSATION_KEY);

        if (!conversationId) {
            conversationId = createConversationId();

            sessionStorage.setItem(
                CONVERSATION_KEY,
                conversationId
            );
        }

        // Display the user's message.
        hideWelcomeScreen();
        appendChatMessage("user", message);

        const typingIndicator = showTypingIndicator();

        if (sendButton) {
            sendButton.disabled = true;
            sendButton.classList.add("loading");
        }

        try {
            const result = await apiRequest(
                "/api/genie/chat",
                {
                    method: "POST",
                    token,
                    body: {
                        conversation_id: conversationId,
                        message,
                    },
                }
            );

            if (typingIndicator) {
                typingIndicator.remove();
            }

            if (!result.message) {
                throw new Error(
                    "Genie returned an empty response."
                );
            }

            // Preserve the conversation ID returned by the backend.
            if (result.conversation_id) {
                sessionStorage.setItem(
                    CONVERSATION_KEY,
                    result.conversation_id
                );
            }

            // Display the actual assistant response.
            const assistantArticle = appendChatMessage(
                "assistant",
                result.message
            );

            // Display MCP tool calls and their results.
            renderToolEvents(
                result.tool_events,
                assistantArticle
            );

            // Refresh the cart after Genie adds or views cart items.
            const cartChanged = (result.tool_events || []).some(
                event =>
                    event.name === "add_to_cart" ||
                    event.name === "view_cart"
            );

            if (cartChanged) {
                await loadCart({ silent: true });
            }

            // Display a pending approval notice when present.
            renderApprovalNotice(
                result.approval,
                assistantArticle
            );

            // Clear the previous input after a successful response.
            if (messageInput) {
                messageInput.value = "";
                messageInput.style.height = "auto";
                messageInput.focus();
            }

            return result;

        } catch (error) {

            if (typingIndicator) {
                typingIndicator.remove();
            }

            appendChatMessage(
                "assistant",
                `Sorry, I couldn't process your message.\n\n${error.message}`
            );

            throw error;

        } finally {

            if (sendButton) {
                sendButton.disabled = false;
                sendButton.classList.remove("loading");
            }

        }
    }


    /* =========================================
       CHAT FORM SUBMISSION
    ========================================= */

    if (chatForm && messageInput) {

        chatForm.addEventListener("submit", async event => {

            event.preventDefault();

            if (isSendingMessage) return;

            const message = messageInput.value.trim();

            if (!message) return;

            isSendingMessage = true;

            // Reset only after saving the message locally.
            messageInput.value = "";
            messageInput.style.height = "auto";

            try {

                await sendGenieMessage(message);

            } catch (error) {

                console.error("Genie chat error:", error);

            } finally {

                isSendingMessage = false;

                if (messageInput) {
                    messageInput.focus();
                }

            }
        });
    }


    /* =========================================
       NEW CONVERSATION
    ========================================= */

    document.addEventListener("twiggy:new-chat", () => {

        const newConversationId = createConversationId();

        sessionStorage.setItem(
            CONVERSATION_KEY,
            newConversationId
        );

        sessionStorage.removeItem("twiggy_pending_approval");

        if (messagesContainer) {
            messagesContainer.replaceChildren();
        }

        if (messageInput) {
            messageInput.value = "";
            messageInput.style.height = "auto";
            messageInput.focus();
        }

        showWelcomeScreen();
    });




    /* =========================================
       F4 - LIVE CART INTEGRATION
    ========================================= */

    const cartEmpty = document.getElementById("cartEmpty");
    const cartItemsContainer = document.getElementById("cartItems");
    const cartItemCount = document.getElementById("cartItemCount");
    const cartSubtotal = document.getElementById("cartSubtotal");
    const cartDeliveryFee = document.getElementById("cartDeliveryFee");
    const cartTotal = document.getElementById("cartTotal");
    const checkoutBtn = document.getElementById("checkoutBtn");

    let isCartUpdating = false;
    let cartToastTimer = null;
    let isCreatingOrderPreview = false;
    let isApprovalActionInProgress = false;


    /* =========================================
       CART NOTIFICATIONS
    ========================================= */

    function showCartToast(message) {
        const toast = document.getElementById("toast");

        if (!toast) return;

        toast.textContent = message;
        toast.classList.add("show");

        window.clearTimeout(cartToastTimer);

        cartToastTimer = window.setTimeout(() => {
            toast.classList.remove("show");
        }, 2800);
    }


    /* =========================================
       CURRENCY FORMATTER
    ========================================= */

    function formatINR(value) {
        const amount = Number(value);

        if (!Number.isFinite(amount)) {
            return "₹0.00";
        }

        return new Intl.NumberFormat("en-IN", {
            style: "currency",
            currency: "INR",
            minimumFractionDigits: 2,
            maximumFractionDigits: 2,
        }).format(amount);
    }


    /* =========================================
       CREATE CART ACTION BUTTONS
    ========================================= */

    function createCartActionButton(label, action, item) {
        const button = document.createElement("button");

        button.type = "button";
        button.textContent = label;

        button.dataset.cartAction = action;
        button.dataset.dishId = item.dish_id;
        button.dataset.quantity = String(item.quantity);

        button.setAttribute(
            "aria-label",
            `${action} ${item.name}`
        );

        button.className =
            action === "remove"
                ? "cart-remove-btn"
                : "cart-qty-btn";

        return button;
    }


    /* =========================================
       RENDER CART ITEMS
    ========================================= */

    function renderCart(cart) {
        if (!cartItemsContainer) return;

        const items = Array.isArray(cart?.items)
            ? cart.items
            : [];

        cartItemsContainer.replaceChildren();

        // Empty cart state.
        if (cartEmpty) {
            cartEmpty.hidden = items.length > 0;
        }

        // Item count represents total units.
        if (cartItemCount) {
            cartItemCount.textContent = String(
                cart?.item_count ?? 0
            );
        }

        const subtotal = Number(cart?.subtotal ?? 0);

        if (cartSubtotal) {
            cartSubtotal.textContent = formatINR(subtotal);
        }

        // Delivery fee is calculated during order preview,
        // not returned by the current cart API.
        if (cartDeliveryFee) {
            cartDeliveryFee.textContent = "₹0.00";
        }

        if (cartTotal) {
            cartTotal.textContent = formatINR(subtotal);
        }


       // Enable preview only when the cart contains items.
        if (checkoutBtn) {
            checkoutBtn.disabled =
                items.length === 0 || isCreatingOrderPreview;

            checkoutBtn.title = items.length > 0
                ? "Review your order before approval."
                : "Add items to your cart first.";
        }


        // Create a card for each cart item.
        items.forEach(item => {
            const card = document.createElement("article");
            card.className = "cart-item-card";

            const top = document.createElement("div");
            top.className = "cart-item-top";

            const info = document.createElement("div");
            info.className = "cart-item-info";

            const name = document.createElement("h4");
            name.textContent = item.name;

            const meta = document.createElement("p");
            meta.textContent =
                `${item.dish_id} · ${formatINR(item.unit_price)} each`;

            info.append(name, meta);

            const lineTotal = document.createElement("strong");
            lineTotal.className = "cart-line-total";
            lineTotal.textContent = formatINR(item.line_total);

            top.append(info, lineTotal);


            const bottom = document.createElement("div");
            bottom.className = "cart-item-bottom";

            const quantityControls = document.createElement("div");
            quantityControls.className = "cart-quantity-controls";

            const decrease = createCartActionButton(
                "−",
                "decrease",
                item
            );

            const quantity = document.createElement("span");
            quantity.className = "cart-quantity";
            quantity.textContent = String(item.quantity);

            const increase = createCartActionButton(
                "+",
                "increase",
                item
            );

            quantityControls.append(
                decrease,
                quantity,
                increase
            );

            const remove = createCartActionButton(
                "Remove",
                "remove",
                item
            );

            bottom.append(quantityControls, remove);

            card.append(top, bottom);

            cartItemsContainer.appendChild(card);
        });
    }


    /* =========================================
       FETCH AUTHENTICATED USER CART
    ========================================= */

    async function loadCart(options = {}) {
        const token = sessionStorage.getItem(TOKEN_KEY);

        if (!token) {
            return null;
        }

        try {
            const cart = await apiRequest("/api/cart", {
                token,
            });

            renderCart(cart);

            return cart;

        } catch (error) {
            console.error("Cart loading failed:", error);

            if (!options.silent) {
                showCartToast(
                    `Could not load cart: ${error.message}`
                );
            }

            return null;
        }
    }


    /* =========================================
       CART MUTATIONS
    ========================================= */

    async function updateCartItem(action, dishId, currentQuantity) {
        if (isCartUpdating) return;

        const token = sessionStorage.getItem(TOKEN_KEY);

        if (!token) {
            showCartToast("Please authenticate first.");
            return;
        }

        isCartUpdating = true;

        cartItemsContainer
            ?.querySelectorAll("button")
            .forEach(button => {
                button.disabled = true;
            });

        try {
            let method;
            let path;
            let body;

            if (action === "increase") {
                method = "POST";
                path = "/api/cart/items";

                body = {
                    dish_id: dishId,
                    quantity: 1,
                };

            } else if (
                action === "decrease" &&
                currentQuantity > 1
            ) {
                method = "PATCH";
                path = `/api/cart/items/${encodeURIComponent(dishId)}`;

                body = {
                    quantity: currentQuantity - 1,
                };

            } else {
                method = "DELETE";
                path = `/api/cart/items/${encodeURIComponent(dishId)}`;
            }

            const updatedCart = await apiRequest(path, {
                method,
                token,
                body,
            });

            renderCart(updatedCart);

            showCartToast(
                action === "remove"
                    ? "Item removed from your cart."
                    : "Cart updated successfully."
            );

        } catch (error) {
            console.error("Cart update failed:", error);

            showCartToast(error.message);

            // Reload authoritative state after a failed mutation.
            await loadCart({ silent: true });

        } finally {
            isCartUpdating = false;
        }
    }


    /* =========================================
       CART BUTTON EVENT DELEGATION
    ========================================= */

    if (cartItemsContainer) {
        cartItemsContainer.addEventListener("click", async event => {
            const button = event.target.closest(
                "[data-cart-action]"
            );

            if (!button || isCartUpdating) return;

            const action = button.dataset.cartAction;
            const dishId = button.dataset.dishId;
            const quantity = Number(button.dataset.quantity);

            if (!dishId) return;

            await updateCartItem(
                action,
                dishId,
                quantity
            );
        });
    }


    /* =========================================
       INITIAL AND AUTOMATIC CART REFRESH
    ========================================= */

    // Refresh the cart whenever an authenticated session is active.
    // This is also called after login and demo authentication.




    /* =========================================
    F5.1 - ORDER PREVIEW
    ========================================= */

    /* =========================================
       F5.2 - EXPLICIT APPROVAL AND PLACEMENT
    ========================================= */

    function readPendingApproval() {
        try {
            const value = sessionStorage.getItem("twiggy_pending_approval");
            if (!value) return null;

            const approval = JSON.parse(value);

            return approval && typeof approval === "object"
                ? approval
                : null;
        } catch (error) {
            console.warn("Could not read the pending approval.", error);
            return null;
        }
    }


    function savePendingApproval(approval, preview) {
        const record = {
            ...approval,
            preview: preview || approval.preview || null,
        };

        sessionStorage.setItem(
            "twiggy_pending_approval",
            JSON.stringify(record)
        );

        return record;
    }


    function isPendingApprovalExpired(approval, preview) {
        const expiry =
            approval?.expires_at ||
            preview?.confirmation_expires_at;

        if (!expiry) return false;

        const expiryTime = Date.parse(expiry);

        return Number.isFinite(expiryTime) &&
            expiryTime <= Date.now();
    }


    function createApprovalActionButton(label, variant = "primary") {
        const button = document.createElement("button");

        button.type = "button";
        button.className = `approval-action-btn ${variant}`;
        button.textContent = label;

        return button;
    }


    function renderApprovalActions(
        actionsContainer,
        statusElement,
        safetyNote,
        approval,
        preview
    ) {
        actionsContainer.replaceChildren();

        const status = String(approval?.status || "pending_primary_approval");
        const highValue = Boolean(
            preview?.requires_additional_confirmation ||
            approval?.requires_additional_confirmation ||
            Number(preview?.total_amount || 0) > 2000
        );

        statusElement.textContent = `Approval status: ${status}`;

        if (status === "placed" || approval?.order_id) {
            if (safetyNote) {
                safetyNote.textContent =
                    "Your order has been placed successfully.";
            }
            return;
        }

        if (status === "rejected") {
            if (safetyNote) {
                safetyNote.textContent =
                    "This order preview was rejected. Create a new preview to start again.";
            }
            return;
        }

        if (isPendingApprovalExpired(approval, preview)) {
            if (safetyNote) {
                safetyNote.textContent =
                    "This preview has expired. Create a new preview before approving or placing an order.";
            }

            const expired = document.createElement("p");
            expired.className = "approval-action-note";
            expired.textContent =
                "The five-minute order confirmation window has ended.";
            actionsContainer.appendChild(expired);
            return;
        }

        if (status === "pending_primary_approval") {
            if (safetyNote) {
                safetyNote.textContent =
                    "Review the order above. No approval has been recorded and no order has been placed.";
            }

            const note = document.createElement("p");
            note.className = "approval-action-note";
            note.textContent =
                highValue
                    ? "This order is above ₹2,000 and will require a second approval."
                    : "Click Approve Order only after checking the restaurant, items and total.";
            actionsContainer.appendChild(note);

            const approveButton = createApprovalActionButton("Approve Order");
            approveButton.addEventListener("click", () => {
                void submitApprovalDecision(
                    "primary",
                    actionsContainer,
                    statusElement,
                    safetyNote
                );
            });

            actionsContainer.appendChild(approveButton);
            return;
        }

        if (status === "awaiting_additional_approval") {
            if (safetyNote) {
                safetyNote.textContent =
                    "Primary approval recorded. The order is not ready to place until you provide the additional approval.";
            }

            const note = document.createElement("p");
            note.className = "approval-action-note";
            note.textContent =
                "This order exceeds ₹2,000. Review the total again before confirming the additional approval.";
            actionsContainer.appendChild(note);

            const additionalButton = createApprovalActionButton(
                "Confirm Additional Approval",
                "secondary"
            );

            additionalButton.addEventListener("click", () => {
                void submitApprovalDecision(
                    "additional",
                    actionsContainer,
                    statusElement,
                    safetyNote
                );
            });

            actionsContainer.appendChild(additionalButton);
            return;
        }

        if (status === "ready_to_place") {
            if (safetyNote) {
                safetyNote.textContent =
                    "All required approvals are recorded. The order will be placed only when you click Place Order.";
            }

            const note = document.createElement("p");
            note.className = "approval-action-note";
            note.textContent =
                "Your order has not been placed yet. This is a separate final action.";
            actionsContainer.appendChild(note);

            const placeButton = createApprovalActionButton("Place Order");
            placeButton.addEventListener("click", () => {
                void placeApprovedOrder(
                    actionsContainer,
                    statusElement,
                    safetyNote
                );
            });

            actionsContainer.appendChild(placeButton);
            return;
        }

        if (safetyNote) {
            safetyNote.textContent =
                `The current approval state is "${status}". No order has been placed.`;
        }

        const note = document.createElement("p");
        note.className = "approval-action-note";
        note.textContent =
            "No available action can be taken for this approval state.";
        actionsContainer.appendChild(note);
    }


    async function submitApprovalDecision(
        stage,
        actionsContainer,
        statusElement,
        safetyNote
    ) {
        if (isApprovalActionInProgress) return;

        const pending = readPendingApproval();
        const preview = pending?.preview;

        if (!pending?.approval_id || !preview) {
            showCartToast("No active order preview was found. Create a new preview.");
            return;
        }

        const expectedStatus = stage === "primary"
            ? "pending_primary_approval"
            : "awaiting_additional_approval";

        if (pending.status !== expectedStatus) {
            showCartToast(
                "This approval step is no longer available. Refresh the order preview."
            );
            return;
        }

        if (isPendingApprovalExpired(pending, preview)) {
            renderApprovalActions(
                actionsContainer,
                statusElement,
                safetyNote,
                pending,
                preview
            );
            showCartToast("The order preview has expired. Please create a new preview.");
            return;
        }

        const token = sessionStorage.getItem(TOKEN_KEY);

        if (!token) {
            authOverlay.hidden = false;
            switchAuthMode("login");
            return;
        }

        isApprovalActionInProgress = true;

        actionsContainer.querySelectorAll("button").forEach(button => {
            button.disabled = true;
        });

        const endpoint =
            `/api/orders/approvals/${encodeURIComponent(pending.approval_id)}/${stage}`;

        try {
            // This request is sent only from the corresponding user-click handler.
            const updatedApproval = await apiRequest(
                endpoint,
                {
                    method: "POST",
                    token,
                    body: {
                        approved: true,
                    },
                }
            );

            const updatedRecord = savePendingApproval(
                {
                    ...pending,
                    ...updatedApproval,
                },
                preview
            );

            renderApprovalActions(
                actionsContainer,
                statusElement,
                safetyNote,
                updatedRecord,
                preview
            );

            showCartToast(
                stage === "primary"
                    ? "Primary approval recorded."
                    : "Additional approval recorded."
            );

        } catch (error) {
            console.error(`${stage} approval failed:`, error);

            showCartToast(
                `Approval could not be recorded: ${error.message}`
            );

            renderApprovalActions(
                actionsContainer,
                statusElement,
                safetyNote,
                pending,
                preview
            );

        } finally {
            isApprovalActionInProgress = false;
        }
    }


    async function placeApprovedOrder(
        actionsContainer,
        statusElement,
        safetyNote
    ) {
        if (isApprovalActionInProgress) return;

        const pending = readPendingApproval();
        const preview = pending?.preview;

        if (!pending?.approval_id || !preview) {
            showCartToast("No active approved order was found. Create a new preview.");
            return;
        }

        if (pending.status !== "ready_to_place") {
            showCartToast("The required approvals have not all been recorded.");
            return;
        }

        if (isPendingApprovalExpired(pending, preview)) {
            renderApprovalActions(
                actionsContainer,
                statusElement,
                safetyNote,
                pending,
                preview
            );
            showCartToast("The order preview has expired. Please create a new preview.");
            return;
        }

        const token = sessionStorage.getItem(TOKEN_KEY);

        if (!token) {
            authOverlay.hidden = false;
            switchAuthMode("login");
            return;
        }

        const requiresAdditionalConfirmation = Boolean(
            preview.requires_additional_confirmation ||
            pending.requires_additional_confirmation ||
            Number(preview.total_amount || 0) > 2000
        );

        isApprovalActionInProgress = true;

        actionsContainer.querySelectorAll("button").forEach(button => {
            button.disabled = true;
        });

        try {
            // Placement is a separate user-click action, not an LLM tool call.
            const order = await apiRequest(
                "/api/orders/place",
                {
                    method: "POST",
                    token,
                    body: {
                        approval_id: pending.approval_id,
                        additional_confirmation:
                            requiresAdditionalConfirmation,
                    },
                }
            );

            sessionStorage.removeItem("twiggy_pending_approval");

            statusElement.textContent = "Approval status: placed";

            if (safetyNote) {
                safetyNote.textContent =
                    "Your order has been successfully placed.";
            }

            actionsContainer.replaceChildren();

            const success = document.createElement("div");
            success.className = "order-placement-success";

            const heading = document.createElement("strong");
            heading.textContent = "Order placed successfully";

            const orderId = document.createElement("p");
            orderId.textContent = `Order ID: ${order.order_id}`;

            const orderStatus = document.createElement("p");
            orderStatus.textContent = `Status: ${order.status}`;

            const delivery = document.createElement("p");
            delivery.textContent =
                `Estimated delivery: ${order.estimated_delivery_minutes} minutes`;

            success.append(
                heading,
                orderId,
                orderStatus,
                delivery
            );

            actionsContainer.appendChild(success);

            showCartToast("Your order has been placed successfully.");

            // The backend consumes the cart in the same transaction as placement.
            await loadCart({ silent: true });

            scrollChatToBottom();

        } catch (error) {
            console.error("Order placement failed:", error);

            showCartToast(
                `Order could not be placed: ${error.message}`
            );

            renderApprovalActions(
                actionsContainer,
                statusElement,
                safetyNote,
                pending,
                preview
            );

        } finally {
            isApprovalActionInProgress = false;
        }
    }


    function renderCheckoutPreview(preview, approval) {
        hideWelcomeScreen();

        const article = appendChatMessage(
            "assistant",
            "Your order preview is ready. Please review all details carefully. No order has been placed."
        );

        const card = document.createElement("section");
        card.className = "order-preview-card";

        const heading = document.createElement("h3");
        heading.textContent = "Order Preview";

        const restaurant = document.createElement("p");
        restaurant.textContent =
            `Restaurant: ${preview.restaurant_name}`;

        const itemsHeading = document.createElement("h4");
        itemsHeading.textContent = "Items";

        const list = document.createElement("div");
        list.className = "order-preview-items";

        preview.items.forEach(item => {
            const row = document.createElement("div");
            row.className = "order-preview-item";

            const details = document.createElement("span");
            details.textContent =
                `${item.name} × ${item.quantity}`;

            const price = document.createElement("strong");
            price.textContent = formatINR(item.line_total);

            row.append(details, price);
            list.appendChild(row);
        });

        const summary = document.createElement("div");
        summary.className = "order-preview-summary";

        const summaryRows = [
            ["Subtotal", preview.subtotal],
            ["Delivery fee", preview.delivery_fee],
            ["Total", preview.total_amount],
        ];

        summaryRows.forEach(([label, value]) => {
            const row = document.createElement("div");
            row.className = "order-preview-total-row";

            const name = document.createElement("span");
            name.textContent = label;

            const amount = document.createElement("strong");
            amount.textContent = formatINR(value);

            row.append(name, amount);
            summary.appendChild(row);
        });

        const delivery = document.createElement("p");
        delivery.textContent =
            `Estimated delivery: ${preview.estimated_delivery_minutes} minutes`;

        const address = document.createElement("p");
        address.textContent =
            `Delivery destination: ${preview.delivery_address}`;

        const expiry = document.createElement("p");
        expiry.textContent =
            `Confirmation expires: ${new Date(
                preview.confirmation_expires_at
            ).toLocaleString()}`;

        const approvalStatus = document.createElement("p");
        approvalStatus.className = "approval-status";
        approvalStatus.textContent =
            `Approval status: ${approval.status}`;

        card.append(
            heading,
            restaurant,
            itemsHeading,
            list,
            summary,
            delivery,
            address,
            expiry,
            approvalStatus
        );

        if (preview.requires_additional_confirmation) {
            const warning = document.createElement("p");
            warning.className = "approval-warning";
            warning.textContent =
                "This order exceeds ₹2,000 and requires an additional explicit approval.";
            card.appendChild(warning);
        }

        const safetyNote = document.createElement("p");
        safetyNote.className = "approval-action-safety-note";
        safetyNote.textContent =
            "This is only a preview. Your order has not been approved or placed.";

        const actionsContainer = document.createElement("div");
        actionsContainer.className = "order-approval-actions";

        card.append(safetyNote, actionsContainer);
        article.appendChild(card);

        const pendingRecord = savePendingApproval(
            approval,
            preview
        );

        renderApprovalActions(
            actionsContainer,
            approvalStatus,
            safetyNote,
            pendingRecord,
            preview
        );

        scrollChatToBottom();
    }


    async function createOrderPreview() {
        if (isCreatingOrderPreview) return;

        const token = sessionStorage.getItem(TOKEN_KEY);

        if (!token) {
            authOverlay.hidden = false;
            switchAuthMode("login");
            return;
        }

        let conversationId =
            sessionStorage.getItem(CONVERSATION_KEY);

        if (!conversationId) {
            conversationId = createConversationId();

            sessionStorage.setItem(
                CONVERSATION_KEY,
                conversationId
            );
        }

        isCreatingOrderPreview = true;

        if (checkoutBtn) {
            checkoutBtn.disabled = true;
            checkoutBtn.textContent = "Creating preview...";
        }

        try {
            // Step 1: Generate a fresh, short-lived order preview.
            const preview = await apiRequest(
                "/api/orders/preview",
                {
                    method: "POST",
                    token,
                }
            );

            // Step 2: Register a persistent approval record.
            // This does NOT record user approval.
            const approval = await apiRequest(
                "/api/orders/approvals",
                {
                    method: "POST",
                    token,
                    body: {
                        confirmation_id: preview.confirmation_id,
                        conversation_id: conversationId,
                    },
                }
            );

            sessionStorage.setItem(
                "twiggy_pending_approval",
                JSON.stringify({
                    ...approval,
                    preview,
                })
            );

            renderCheckoutPreview(preview, approval);

            showCartToast(
                "Order preview created. Please review it."
            );

        } catch (error) {
            console.error("Order preview failed:", error);

            appendChatMessage(
                "assistant",
                `I couldn't create the order preview.\n\n${error.message}`
            );

        } finally {
            isCreatingOrderPreview = false;

            if (checkoutBtn) {
                checkoutBtn.innerHTML =
                    'Preview order <span>→</span>';
            }

            await loadCart({ silent: true });
        }
    }


    // Connect the Preview Order button.
    if (checkoutBtn) {
        checkoutBtn.addEventListener(
            "click",
            createOrderPreview
        );
    }





    /* =========================================
       F6 - ORDER HISTORY, TRACKING AND CANCELLATION
    ========================================= */

    const orderHistoryNav = Array.from(
        document.querySelectorAll(".nav-item")
    ).find(button => button.textContent.toLowerCase().includes("order history"));

    const assistantNav = Array.from(
        document.querySelectorAll(".nav-item")
    ).find(button => button.textContent.toLowerCase().includes("ai assistant"));

    const composerArea = document.querySelector(".composer-area");
    const pageHeading = document.querySelector(".topbar-left h2");
    const pageEyebrow = document.querySelector(".topbar-left .eyebrow");

    const originalHeading = pageHeading?.textContent || "Genie Assistant";
    const originalEyebrow = pageEyebrow?.textContent || "YOUR PERSONAL FOOD COMPANION";

    const ORDER_PAGE_SIZE = 20;
    let orderHistoryView = null;
    let orderHistoryContent = null;
    let orderHistoryOrders = [];
    let orderHistoryTotal = 0;
    let isLoadingOrderHistory = false;
    const orderActionInProgress = new Set();

    function setWorkspaceNavigation(activeButton) {
        [assistantNav, orderHistoryNav].forEach(button => {
            if (!button) return;
            button.classList.toggle("active", button === activeButton);
            button.setAttribute(
                "aria-current",
                button === activeButton ? "page" : "false"
            );
        });
    }

    function createHistoryElement(tag, className, text) {
        const element = document.createElement(tag);
        if (className) element.className = className;
        if (text !== undefined && text !== null) {
            element.textContent = String(text);
        }
        return element;
    }

    function formatOrderDate(value) {
        if (!value) return "Date unavailable";
        const date = new Date(value);
        if (Number.isNaN(date.getTime())) return "Date unavailable";
        return date.toLocaleString("en-IN", {
            dateStyle: "medium",
            timeStyle: "short",
        });
    }

    function orderStatusClass(status) {
        return String(status || "unknown")
            .toLowerCase()
            .replace(/[^a-z0-9_-]/g, "-");
    }

    function createOrderStatusBadge(status) {
        const badge = createHistoryElement(
            "span",
            `order-status-badge status-${orderStatusClass(status)}`,
            status || "UNKNOWN"
        );
        return badge;
    }

    function renderOrderTimeline(statusHistory, container) {
        const heading = createHistoryElement("h4", "order-detail-heading", "Status timeline");
        container.appendChild(heading);

        const entries = Array.isArray(statusHistory) ? statusHistory : [];
        if (entries.length === 0) {
            container.appendChild(
                createHistoryElement("p", "order-muted", "No status history is available yet.")
            );
            return;
        }

        const list = createHistoryElement("ol", "order-status-timeline");
        entries.forEach(entry => {
            const item = createHistoryElement("li", "order-timeline-item");
            const status = createHistoryElement(
                "strong",
                "order-timeline-status",
                entry.status || "UNKNOWN"
            );
            const time = createHistoryElement(
                "time",
                "order-timeline-time",
                formatOrderDate(entry.created_at)
            );
            const note = createHistoryElement(
                "p",
                "order-timeline-note",
                entry.note || "Status updated."
            );
            item.append(status, time, note);
            list.appendChild(item);
        });
        container.appendChild(list);
    }

    function renderOrderDetails(order, detailsContainer) {
        detailsContainer.replaceChildren();

        const delivery = createHistoryElement("p", "order-detail-line");
        delivery.append(
            createHistoryElement("strong", "", "Delivery destination: "),
            document.createTextNode(order.delivery_address || "Not available")
        );

        const eta = createHistoryElement("p", "order-detail-line");
        eta.append(
            createHistoryElement("strong", "", "Estimated delivery: "),
            document.createTextNode(
                Number.isFinite(Number(order.estimated_delivery_minutes))
                    ? `${order.estimated_delivery_minutes} minutes (simulated)`
                    : "Not available"
            )
        );

        detailsContainer.append(delivery, eta);

        const itemsHeading = createHistoryElement("h4", "order-detail-heading", "Items");
        detailsContainer.appendChild(itemsHeading);

        const itemList = createHistoryElement("div", "order-detail-items");
        (Array.isArray(order.items) ? order.items : []).forEach(item => {
            const row = createHistoryElement("div", "order-detail-item");
            const label = createHistoryElement(
                "span",
                "",
                `${item.name || item.dish_id} × ${item.quantity}`
            );
            const amount = createHistoryElement(
                "strong",
                "",
                formatINR(item.line_total)
            );
            row.append(label, amount);
            itemList.appendChild(row);
        });
        detailsContainer.appendChild(itemList);

        const totals = createHistoryElement("div", "order-detail-totals");
        [
            ["Subtotal", order.subtotal],
            ["Delivery fee", order.delivery_fee],
            ["Total", order.total_amount],
        ].forEach(([label, amount]) => {
            const row = createHistoryElement(
                "div",
                label === "Total" ? "order-detail-total-row grand-total" : "order-detail-total-row"
            );
            row.append(
                createHistoryElement("span", "", label),
                createHistoryElement("strong", "", formatINR(amount))
            );
            totals.appendChild(row);
        });
        detailsContainer.appendChild(totals);

        renderOrderTimeline(order.status_history, detailsContainer);
    }

    function updateOrderInHistory(updatedOrder) {
        const index = orderHistoryOrders.findIndex(
            order => order.order_id === updatedOrder.order_id
        );
        if (index >= 0) {
            orderHistoryOrders[index] = updatedOrder;
        }
        renderOrderHistoryCards();
    }

    async function refreshOrderStatus(orderId, button) {
        const token = sessionStorage.getItem(TOKEN_KEY);
        if (!token) {
            authOverlay.hidden = false;
            switchAuthMode("login");
            return;
        }
        if (orderActionInProgress.has(orderId)) return;

        orderActionInProgress.add(orderId);
        if (button) {
            button.disabled = true;
            button.textContent = "Refreshing...";
        }

        try {
            // This tracking endpoint may advance the time-based simulator.
            const updatedOrder = await apiRequest(
                `/api/orders/${encodeURIComponent(orderId)}`,
                { token }
            );
            updateOrderInHistory(updatedOrder);
            showCartToast(`Order status updated: ${updatedOrder.status}.`);
        } catch (error) {
            console.error("Order status refresh failed:", error);
            showCartToast(`Could not refresh order: ${error.message}`);
        } finally {
            orderActionInProgress.delete(orderId);
        }
    }

    async function cancelOrderFromHistory(orderId, button) {
        const token = sessionStorage.getItem(TOKEN_KEY);
        if (!token) {
            authOverlay.hidden = false;
            switchAuthMode("login");
            return;
        }
        if (orderActionInProgress.has(orderId)) return;

        const order = orderHistoryOrders.find(item => item.order_id === orderId);
        if (!order) return;

        if (!window.confirm(
            `Cancel this order from ${order.restaurant_name} for ${formatINR(order.total_amount)}?`
        )) {
            return;
        }

        orderActionInProgress.add(orderId);
        if (button) {
            button.disabled = true;
            button.textContent = "Cancelling...";
        }

        try {
            const updatedOrder = await apiRequest(
                `/api/orders/${encodeURIComponent(orderId)}/cancel`,
                { method: "POST", token }
            );
            updateOrderInHistory(updatedOrder);
            showCartToast("Order cancelled successfully.");
        } catch (error) {
            console.error("Order cancellation failed:", error);
            showCartToast(`Could not cancel order: ${error.message}`);
            await loadOrderHistory();
        } finally {
            orderActionInProgress.delete(orderId);
        }
    }

    function renderOrderHistoryCards() {
        if (!orderHistoryContent) return;
        orderHistoryContent.replaceChildren();

        if (orderHistoryOrders.length === 0) {
            const empty = createHistoryElement("div", "order-history-empty");
            empty.append(
                createHistoryElement("div", "order-history-empty-icon", "◷"),
                createHistoryElement("h3", "", "No orders yet"),
                createHistoryElement(
                    "p",
                    "",
                    "Once you place an order, it will appear here with its items and delivery status."
                )
            );
            orderHistoryContent.appendChild(empty);
            return;
        }

        const count = createHistoryElement(
            "p",
            "order-history-count",
            `${orderHistoryTotal} ${orderHistoryTotal === 1 ? "order" : "orders"} found`
        );
        orderHistoryContent.appendChild(count);

        orderHistoryOrders.forEach(order => {
            const card = createHistoryElement("article", "order-history-card");
            const header = createHistoryElement("div", "order-history-card-header");
            const restaurantBlock = createHistoryElement("div", "order-history-restaurant");
            restaurantBlock.append(
                createHistoryElement("h3", "", order.restaurant_name || "Restaurant"),
                createHistoryElement("p", "", formatOrderDate(order.created_at))
            );
            header.append(restaurantBlock, createOrderStatusBadge(order.status));

            const itemSummary = createHistoryElement("div", "order-history-items");
            (Array.isArray(order.items) ? order.items : []).forEach(item => {
                const row = createHistoryElement("div", "order-history-item");
                row.append(
                    createHistoryElement("span", "", `${item.name || item.dish_id} × ${item.quantity}`),
                    createHistoryElement("strong", "", formatINR(item.line_total))
                );
                itemSummary.appendChild(row);
            });

            const footer = createHistoryElement("div", "order-history-card-footer");
            footer.append(
                createHistoryElement("span", "order-history-order-id", `Order ID: ${order.order_id}`),
                createHistoryElement("strong", "order-history-total", formatINR(order.total_amount))
            );

            const actions = createHistoryElement("div", "order-history-actions");
            const detailsButton = createHistoryElement("button", "order-history-btn secondary", "View details");
            detailsButton.type = "button";
            const trackButton = createHistoryElement("button", "order-history-btn", "Refresh status");
            trackButton.type = "button";

            const details = createHistoryElement("div", "order-history-details");
            details.hidden = true;
            renderOrderDetails(order, details);

            detailsButton.addEventListener("click", () => {
                details.hidden = !details.hidden;
                detailsButton.textContent = details.hidden ? "View details" : "Hide details";
            });

            trackButton.addEventListener("click", () => {
                void refreshOrderStatus(order.order_id, trackButton);
            });

            actions.append(detailsButton, trackButton);

            if (["PLACED", "ACCEPTED"].includes(String(order.status).toUpperCase())) {
                const cancelButton = createHistoryElement("button", "order-history-btn danger", "Cancel order");
                cancelButton.type = "button";
                cancelButton.addEventListener("click", () => {
                    void cancelOrderFromHistory(order.order_id, cancelButton);
                });
                actions.appendChild(cancelButton);
            }

            card.append(header, itemSummary, footer, actions, details);
            orderHistoryContent.appendChild(card);
        });

        if (orderHistoryOrders.length < orderHistoryTotal) {
            const loadMore = createHistoryElement("button", "order-history-load-more", "Load more orders");
            loadMore.type = "button";
            loadMore.addEventListener("click", () => {
                void loadOrderHistory({ append: true });
            });
            orderHistoryContent.appendChild(loadMore);
        }
    }

    function ensureOrderHistoryView() {
        if (orderHistoryView) return;

        orderHistoryView = createHistoryElement("section", "order-history-view");
        orderHistoryView.setAttribute("aria-label", "Order history");

        const heading = createHistoryElement("div", "order-history-heading");
        heading.append(
            createHistoryElement("p", "eyebrow", "YOUR ORDERS"),
            createHistoryElement("h1", "", "Order history"),
            createHistoryElement(
                "p",
                "order-history-description",
                "Review previous orders, check delivery progress, or cancel an eligible order."
            )
        );

        orderHistoryContent = createHistoryElement("div", "order-history-content");
        orderHistoryView.append(heading, orderHistoryContent);
        chatStage?.appendChild(orderHistoryView);
    }

    async function loadOrderHistory(options = {}) {
        const token = sessionStorage.getItem(TOKEN_KEY);
        if (!token) {
            authOverlay.hidden = false;
            switchAuthMode("login");
            return;
        }
        if (isLoadingOrderHistory) return;

        ensureOrderHistoryView();
        isLoadingOrderHistory = true;

        if (!options.append) {
            orderHistoryOrders = [];
            orderHistoryContent.replaceChildren(
                createHistoryElement("p", "order-history-loading", "Loading your orders...")
            );
        } else {
            const loadMoreButton = orderHistoryContent.querySelector(".order-history-load-more");
            if (loadMoreButton) {
                loadMoreButton.disabled = true;
                loadMoreButton.textContent = "Loading...";
            }
        }

        const offset = options.append ? orderHistoryOrders.length : 0;

        try {
            const result = await apiRequest(
                `/api/orders/?limit=${ORDER_PAGE_SIZE}&offset=${offset}`,
                { token }
            );

            const newOrders = Array.isArray(result.orders) ? result.orders : [];
            orderHistoryOrders = options.append
                ? [...orderHistoryOrders, ...newOrders]
                : newOrders;
            orderHistoryTotal = Number(result.total || 0);
            renderOrderHistoryCards();
        } catch (error) {
            console.error("Order history loading failed:", error);
            orderHistoryContent.replaceChildren();
            const errorPanel = createHistoryElement("div", "order-history-error");
            errorPanel.append(
                createHistoryElement("p", "", `Could not load order history: ${error.message}`)
            );
            const retry = createHistoryElement("button", "order-history-btn", "Try again");
            retry.type = "button";
            retry.addEventListener("click", () => void loadOrderHistory());
            errorPanel.appendChild(retry);
            orderHistoryContent.appendChild(errorPanel);
        } finally {
            isLoadingOrderHistory = false;
        }
    }

    function showOrderHistory() {
        const token = sessionStorage.getItem(TOKEN_KEY);
        if (!token) {
            authOverlay.hidden = false;
            switchAuthMode("login");
            return;
        }

        ensureOrderHistoryView();
        if (welcomeScreen) welcomeScreen.style.display = "none";
        if (messagesContainer) messagesContainer.style.display = "none";
        if (composerArea) composerArea.style.display = "none";
        orderHistoryView.style.display = "block";
        if (pageHeading) pageHeading.textContent = "Order history";
        if (pageEyebrow) pageEyebrow.textContent = "YOUR ORDERS";
        setWorkspaceNavigation(orderHistoryNav);
        void loadOrderHistory();
        chatStage?.scrollTo({ top: 0, behavior: "smooth" });
    }

    function showAssistantWorkspace() {
        if (orderHistoryView) orderHistoryView.style.display = "none";
        if (messagesContainer) messagesContainer.style.display = "";
        if (composerArea) composerArea.style.display = "";
        if (pageHeading) pageHeading.textContent = originalHeading;
        if (pageEyebrow) pageEyebrow.textContent = originalEyebrow;

        const hasMessages = Boolean(messagesContainer?.children.length);
        if (welcomeScreen) {
            welcomeScreen.style.display = hasMessages ? "none" : "";
        }
        if (chatStage) {
            chatStage.classList.toggle("has-messages", hasMessages);
            chatStage.scrollTo({
                top: chatStage.scrollHeight,
                behavior: "smooth",
            });
        }
        setWorkspaceNavigation(assistantNav);
    }

    orderHistoryNav?.addEventListener("click", showOrderHistory);
    assistantNav?.addEventListener("click", showAssistantWorkspace);

    document.addEventListener("twiggy:new-chat", showAssistantWorkspace);


    // Initialize authentication on page load.
    restoreSession();

});
