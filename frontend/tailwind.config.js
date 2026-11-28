/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        mono: {
          black: "#000000",
          white: "#FFFFFF",
          charcoal: "#1A1A1A",
          gray: "#6B6B6B",
          border: "#D9D9D9",
          surface: "#F2F2F2",
        },
      },
      fontFamily: {
        sans: ["Inter", "Poppins", "Helvetica", "sans-serif"],
      },
    },
  },
  plugins: [],
};
