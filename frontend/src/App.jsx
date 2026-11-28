import { BrowserRouter, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout.jsx";
import AboutHelpPage from "./pages/AboutHelpPage.jsx";
import AskQuestionsPage from "./pages/AskQuestionsPage.jsx";
import HistoryPage from "./pages/HistoryPage.jsx";
import HomePage from "./pages/HomePage.jsx";
import NotFoundPage from "./pages/NotFoundPage.jsx";
import SummaryPage from "./pages/SummaryPage.jsx";

export default function App() {
  return (
    <BrowserRouter>
      <Layout>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/summary/:id" element={<SummaryPage />} />
          <Route path="/ask" element={<AskQuestionsPage />} />
          <Route path="/ask/:id" element={<AskQuestionsPage />} />
          <Route path="/history" element={<HistoryPage />} />
          <Route path="/about" element={<AboutHelpPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}
