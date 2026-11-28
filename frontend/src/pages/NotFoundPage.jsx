import { Link } from "react-router-dom";
import { ArrowLeft } from "lucide-react";

export default function NotFoundPage() {
  return (
    <div className="max-w-xl mx-auto py-16 text-center space-y-6">
      <div className="inline-block border border-[#000000] bg-[#000000] text-[#FFFFFF] text-xs font-mono font-semibold px-3 py-1 uppercase tracking-widest">
        Error 404
      </div>
      <h1 className="text-5xl font-bold tracking-tight text-[#000000]">404</h1>
      <p className="text-base text-[#6B6B6B]">
        The page you requested does not exist or has been moved.
      </p>
      <div>
        <Link to="/" className="btn-primary">
          <ArrowLeft className="w-4 h-4" />
          <span>Back to Home</span>
        </Link>
      </div>
    </div>
  );
}
