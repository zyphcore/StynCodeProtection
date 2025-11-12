const readline = require("readline");

const rl = readline.createInterface({
  input: process.stdin,
  output: process.stdout,
});

const knowledgeBase = {
  hello: "Hi there! How can I help you today?",
  bye: "Goodbye! Have a great day!",
  help: "You can say hello, bye, or ask me anything.",
  default: "Sorry, I don't understand that yet.",
};

function chatbotResponse(input) {
  input = input.toLowerCase().trim();
  for (const key in knowledgeBase) {
    if (input.includes(key)) {
      return knowledgeBase[key];
    }
  }
  return knowledgeBase.default;
}

function main() {
  console.log("Welcome to ChatSim! Type 'exit' to quit.");
  rl.prompt();
  rl.on("line", (line) => {
    if (line.trim().toLowerCase() === "exit") {
      console.log("Exiting ChatSim. Bye!");
      rl.close();
      return;
    }
    const response = chatbotResponse(line);
    console.log("Bot:", response);
    rl.prompt();
  });
}

main();
