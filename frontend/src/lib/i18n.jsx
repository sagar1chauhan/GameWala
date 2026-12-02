import { createContext, useContext, useState } from "react";

// Key customer-facing strings in English and Hindi
const T = {
  en: {
    lang: "हिंदी", search: "Search consoles, games, accessories…", cart: "Cart", login: "Login", account: "My account",
    addToCart: "Add to cart", buyNow: "Buy now", outOfStock: "Out of stock", inStock: "In stock", checkPin: "Check delivery",
    similar: "Similar products", together: "Frequently bought together", accessories: "Accessories & games for this", recent: "Recently viewed",
    track: "Track order / repair", sell: "Sell to us", exchange: "Upgrade / Exchange", repair: "Repair", gameLists: "Game lists",
    completeProfile: "Complete your GameWala profile", fullName: "Full name", dob: "Date of birth (optional)", altPhone: "Alternate phone",
    house: "House / street", area: "Area / locality", city: "City", state: "State", pin: "PIN code", custType: "Customer type",
    individual: "Individual", business: "Business", businessName: "Business name", gstin: "GSTIN (optional)",
    terms: "I accept the shop terms and privacy policy", optWa: "Send me updates on WhatsApp", optSms: "Send me updates by SMS",
    submit: "Submit", saved: "Thank you! Your profile is saved.", step: "Step", of: "of", next: "Next", back: "Back",
    mobile: "Mobile number", sendOtp: "Send OTP", verify: "Verify", otp: "OTP", trackTitle: "Track your order, repair or return",
    refId: "Order / Repair / Return ID", needHelp: "Need help? Chat on WhatsApp", email: "Email",
    notifications: "Notifications", allRead: "All read", noNotifications: "No notifications yet.",
  },
  hi: {
    lang: "English", search: "कंसोल, गेम्स, एक्सेसरीज़ खोजें…", cart: "कार्ट", login: "लॉगिन", account: "मेरा खाता",
    addToCart: "कार्ट में डालें", buyNow: "अभी खरीदें", outOfStock: "स्टॉक में नहीं", inStock: "स्टॉक में", checkPin: "डिलीवरी जाँचें",
    similar: "मिलते-जुलते प्रोडक्ट", together: "साथ में ख़रीदे जाते हैं", accessories: "इसके लिए एक्सेसरीज़ और गेम्स", recent: "हाल ही में देखे",
    track: "ऑर्डर / रिपेयर ट्रैक करें", sell: "हमें बेचें", exchange: "अपग्रेड / एक्सचेंज", repair: "रिपेयर", gameLists: "गेम लिस्ट",
    completeProfile: "अपनी GameWala प्रोफ़ाइल पूरी करें", fullName: "पूरा नाम", dob: "जन्म तिथि (वैकल्पिक)", altPhone: "दूसरा फ़ोन नंबर",
    house: "मकान / गली", area: "क्षेत्र / मोहल्ला", city: "शहर", state: "राज्य", pin: "पिन कोड", custType: "ग्राहक का प्रकार",
    individual: "व्यक्तिगत", business: "व्यवसाय", businessName: "व्यवसाय का नाम", gstin: "GSTIN (वैकल्पिक)",
    terms: "मैं दुकान की शर्तें और प्राइवेसी पॉलिसी स्वीकार करता/करती हूँ", optWa: "WhatsApp पर अपडेट भेजें", optSms: "SMS से अपडेट भेजें",
    submit: "जमा करें", saved: "धन्यवाद! आपकी प्रोफ़ाइल सेव हो गई।", step: "चरण", of: "में से", next: "आगे", back: "पीछे",
    mobile: "मोबाइल नंबर", sendOtp: "OTP भेजें", verify: "पुष्टि करें", otp: "OTP", trackTitle: "अपना ऑर्डर, रिपेयर या रिटर्न ट्रैक करें",
    refId: "ऑर्डर / रिपेयर / रिटर्न ID", needHelp: "मदद चाहिए? WhatsApp पर बात करें", email: "ईमेल",
    notifications: "सूचनाएँ", allRead: "सब पढ़ लिया", noNotifications: "अभी कोई सूचना नहीं है।",
  },
};

const Ctx = createContext({ lang: "en", t: (k) => k, toggle: () => {} });

export function I18nProvider({ children }) {
  const [lang, setLang] = useState(() => {
    try {
      return localStorage.getItem("gw_lang") || "en";
    } catch {
      return "en";
    }
  });
  const toggle = () => {
    const n = lang === "en" ? "hi" : "en";
    setLang(n);
    try {
      localStorage.setItem("gw_lang", n);
    } catch {
      /* ignore */
    }
  };
  const t = (k) => T[lang][k] ?? T.en[k] ?? k;
  return <Ctx.Provider value={{ lang, t, toggle }}>{children}</Ctx.Provider>;
}

export const useT = () => useContext(Ctx);
