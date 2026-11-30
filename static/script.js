// Student Management System - front-end logic.
// Talks to the Flask API with fetch() and redraws the page after every change.

const $ = (id) => document.getElementById(id);

let editingId = null;      // id of the student being edited (null = adding)
let toastTimer = null;

// ---------- helpers ----------
function esc(text) {
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
}

function formatId(id) {
    return "S" + String(id).padStart(3, "0");
}

function showToast(message, isError = false) {
    const toast = $("toast");
    toast.textContent = message;
    toast.className = "toast show" + (isError ? " error" : "");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.remove("show"), 3500);
}

async function api(url, method = "GET", body = null) {
    const options = { method, headers: {} };
    if (body) {
        options.headers["Content-Type"] = "application/json";
        options.body = JSON.stringify(body);
    }
    const response = await fetch(url, options);
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || "Something went wrong.");
    return data;
}

// ---------- loading data ----------
async function loadStats() {
    const s = await api("/api/stats");
    $("stat-students").textContent = s.total_students;
    $("stat-courses").textContent = s.total_courses;
    $("stat-average").textContent = s.average_marks;
}

async function loadCourses() {
    const courses = await api("/api/courses");

    // Course dropdown in the student form (keep current selection)
    const select = $("course");
    const selected = select.value;
    select.innerHTML = '<option value="">Select a course</option>' +
        courses.map((c) => `<option value="${c.id}">${esc(c.course_name)}</option>`).join("");
    select.value = selected;

    // Course list with delete buttons
    const list = $("course-list");
    if (courses.length === 0) {
        list.innerHTML = '<li class="meta">No courses yet. Add one above.</li>';
        return;
    }
    list.innerHTML = courses.map((c) => {
        const inUse = c.student_count > 0;
        const meta = `${c.student_count} student${c.student_count === 1 ? "" : "s"}`;
        return `
            <li>
                <div>
                    <div>${esc(c.course_name)}</div>
                    <div class="meta">${meta}</div>
                </div>
                <button class="btn small danger" data-delete-course="${c.id}"
                        ${inUse ? 'disabled title="Assigned to students"' : ""}>Delete</button>
            </li>`;
    }).join("");
}

async function loadStudents() {
    const q = $("search").value.trim();
    const students = await api("/api/students?q=" + encodeURIComponent(q));
    const tbody = $("student-rows");

    tbody.innerHTML = students.map((s) => `
        <tr>
            <td>${formatId(s.id)}</td>
            <td>${esc(s.name)}</td>
            <td>${esc(s.email)}</td>
            <td>${esc(s.phone)}</td>
            <td><span class="badge">${esc(s.course)}</span></td>
            <td>${s.marks}</td>
            <td class="actions">
                <button class="btn small" data-edit="${s.id}">Edit</button>
                <button class="btn small danger" data-delete="${s.id}">Delete</button>
            </td>
        </tr>`).join("");

    $("empty-msg").hidden = students.length > 0;
    // Remember rows so Edit can fill the form without another request
    window._students = students;
}

async function loadNextId() {
    if (editingId !== null) return;
    const data = await api("/api/students/next-id");
    $("student-id").value = formatId(data.next_id);
}

async function refreshAll() {
    try {
        await Promise.all([loadStats(), loadCourses(), loadStudents(), loadNextId()]);
    } catch (err) {
        showToast(err.message, true);
    }
}

// ---------- student form ----------
function resetForm() {
    editingId = null;
    $("student-form").reset();
    $("form-title").textContent = "Add Student";
    $("submit-btn").textContent = "Add Student";
    $("cancel-btn").hidden = true;
    document.querySelectorAll(".invalid").forEach((el) => el.classList.remove("invalid"));
    loadNextId();
}

function validateForm() {
    const checks = [
        ["name", (v) => v.trim() !== "", "Student name is required."],
        ["email", (v) => /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v.trim()), "Please enter a valid email address."],
        ["phone", (v) => /^[0-9+\-\s()]{7,15}$/.test(v.trim()), "Please enter a valid phone number (7-15 digits)."],
        ["course", (v) => v !== "", "Please select a course."],
        ["marks", (v) => v !== "" && Number(v) >= 0 && Number(v) <= 100, "Marks must be a number between 0 and 100."],
    ];
    document.querySelectorAll(".invalid").forEach((el) => el.classList.remove("invalid"));
    for (const [id, isValid, message] of checks) {
        if (!isValid($(id).value)) {
            $(id).classList.add("invalid");
            $(id).focus();
            showToast(message, true);
            return false;
        }
    }
    return true;
}

$("student-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!validateForm()) return;

    const payload = {
        name: $("name").value.trim(),
        email: $("email").value.trim(),
        phone: $("phone").value.trim(),
        course_id: Number($("course").value),
        marks: Number($("marks").value),
    };

    try {
        const result = editingId === null
            ? await api("/api/students", "POST", payload)
            : await api(`/api/students/${editingId}`, "PUT", payload);
        showToast(result.message);
        resetForm();
        await refreshAll();
    } catch (err) {
        showToast(err.message, true);
    }
});

$("cancel-btn").addEventListener("click", resetForm);

// ---------- table actions (edit / delete) ----------
$("student-rows").addEventListener("click", async (event) => {
    const editBtn = event.target.closest("[data-edit]");
    const deleteBtn = event.target.closest("[data-delete]");

    if (editBtn) {
        const id = Number(editBtn.dataset.edit);
        const s = (window._students || []).find((x) => x.id === id);
        if (!s) return;
        editingId = id;
        $("student-id").value = formatId(id);
        $("name").value = s.name;
        $("email").value = s.email;
        $("phone").value = s.phone;
        $("course").value = s.course_id;
        $("marks").value = s.marks;
        $("form-title").textContent = "Edit Student";
        $("submit-btn").textContent = "Save Changes";
        $("cancel-btn").hidden = false;
        $("add-student").scrollIntoView({ behavior: "smooth" });
        $("name").focus();
    }

    if (deleteBtn) {
        const id = Number(deleteBtn.dataset.delete);
        if (!confirm(`Delete student ${formatId(id)}? This cannot be undone.`)) return;
        try {
            const result = await api(`/api/students/${id}`, "DELETE");
            showToast(result.message);
            if (editingId === id) resetForm();
            await refreshAll();
        } catch (err) {
            showToast(err.message, true);
        }
    }
});

// ---------- courses ----------
$("course-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const input = $("course-name");
    const name = input.value.trim();
    if (!name) {
        input.classList.add("invalid");
        input.focus();
        showToast("Course name is required.", true);
        return;
    }
    input.classList.remove("invalid");
    try {
        const result = await api("/api/courses", "POST", { course_name: name });
        showToast(result.message);
        input.value = "";
        await refreshAll();
    } catch (err) {
        showToast(err.message, true);
    }
});

$("course-list").addEventListener("click", async (event) => {
    const btn = event.target.closest("[data-delete-course]");
    if (!btn) return;
    if (!confirm("Delete this course?")) return;
    try {
        const result = await api(`/api/courses/${btn.dataset.deleteCourse}`, "DELETE");
        showToast(result.message);
        await refreshAll();
    } catch (err) {
        showToast(err.message, true);
    }
});

// ---------- search ----------
let searchTimer = null;
$("search").addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => loadStudents().catch((e) => showToast(e.message, true)), 200);
});

// ---------- sidebar highlight ----------
const navLinks = document.querySelectorAll(".sidebar nav a");
navLinks.forEach((link) => link.addEventListener("click", () => {
    navLinks.forEach((l) => l.classList.remove("active"));
    link.classList.add("active");
}));

// ---------- start ----------
refreshAll();
