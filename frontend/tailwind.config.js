/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#17243b",
        muted: "#6d788a",
        line: "#e7ebf1",
        canvas: "#f5f7fa",
        brand: "#3569d4"
      },
      boxShadow: {
        card: "0 2px 8px rgba(21, 37, 64, .04), 0 1px 2px rgba(21, 37, 64, .03)"
      }
    }
  },
  plugins: []
};
