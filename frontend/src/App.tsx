import { Link, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import AskPage from "./pages/AskPage";
import FeedPage from "./pages/FeedPage";
import LoginPage from "./pages/LoginPage";
import ProfilePage from "./pages/ProfilePage";
import QuestionPage from "./pages/QuestionPage";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<FeedPage />} />
        <Route path="questions/:id" element={<QuestionPage />} />
        <Route path="ask" element={<AskPage />} />
        <Route path="login" element={<LoginPage />} />
        <Route path="me" element={<ProfilePage />} />
        <Route
          path="*"
          element={
            <div className="empty">
              <p>Page not found.</p>
              <Link to="/">Back to questions</Link>
            </div>
          }
        />
      </Route>
    </Routes>
  );
}
