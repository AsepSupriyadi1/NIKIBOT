async function sendMessage() {
  const input = document.getElementById("userInput");
  const msg = input.value.trim();
  if (!msg) return;

  addMessage("user", msg);
  input.value = "";

  const res = await fetch("/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message: msg }),
  });

  const data = await res.json();
  addMessage("bot", data.response);
}

function addMessage(sender, text) {
  const container = document.getElementById("messages");
  const msgDiv = document.createElement("div");

  if (sender === "user") {
    msgDiv.className = "text-right my-2 flex justify-end animate-fade-in";
    msgDiv.innerHTML = `
            <div class="bg-blue-600 text-white px-4 py-2 rounded-2xl max-w-[75%]">
              ${text}
            </div>`;
  } else {
    msgDiv.className = "text-left my-2 flex justify-start animate-fade-in";
    msgDiv.innerHTML = `
            <div class="bg-gray-200 text-gray-900 px-4 py-2 rounded-2xl max-w-[75%]">
              ${text}
            </div>`;
  }

  container.appendChild(msgDiv);
  container.scrollTop = container.scrollHeight; // auto scroll ke bawah
}

// Tambahkan animasi halus
const style = document.createElement("style");
style.innerHTML = `
        @keyframes fade-in {
          from { opacity: 0; transform: translateY(5px); }
          to { opacity: 1; transform: translateY(0); }
        }
        .animate-fade-in { animation: fade-in 0.25s ease-in-out; }
      `;
document.head.appendChild(style);
