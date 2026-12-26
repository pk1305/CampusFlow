/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ivory: "#F7F8F4",
        sage: {
          50: "#F2F6F3",
          100: "#E6EFE8",
          200: "#DCE8DF",
          300: "#C1D5C6",
          400: "#92B19B",
          500: "#638973",
          600: "#4F7462",
          700: "#416354",
          800: "#324B40",
          900: "#26332E",
        },
        mist: {
          50: "#F2F6FA",
          100: "#E1E9F4",
          200: "#C8D6EA",
          600: "#486B94",
        },
        sand: {
          50: "#FAF5EE",
          100: "#F2E9DB",
          200: "#EBDDC9",
          300: "#DFC8A8",
          700: "#7A5D36",
        },
        roseMuted: {
          50: "#FBF2F2",
          100: "#F4DFDF",
          600: "#A45555",
          700: "#8B4242",
        },
        amberMuted: {
          50: "#FCF6EC",
          100: "#F5E7CE",
          700: "#8A6326",
        },
        charcoal: "#26332E",
        inkMuted: "#5B6B64",
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', "system-ui", "-apple-system", "sans-serif"],
        serif: ['"Playfair Display"', "Georgia", "serif"],
      },
      borderRadius: {
        xl: "1rem",
        "2xl": "1.25rem",
        "3xl": "1.5rem",
      },
      boxShadow: {
        glass: "0 10px 30px -12px rgba(38, 51, 46, 0.08), 0 2px 6px -1px rgba(38, 51, 46, 0.04)",
        "glass-hover": "0 18px 40px -14px rgba(38, 51, 46, 0.12), 0 4px 12px -2px rgba(38, 51, 46, 0.05)",
        soft: "0 4px 20px -4px rgba(65, 99, 84, 0.08)",
      },
      backdropBlur: {
        glass: "14px",
      },
    },
  },
  plugins: [],
};
