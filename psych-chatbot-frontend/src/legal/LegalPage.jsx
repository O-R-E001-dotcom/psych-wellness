
import { TERMS_OF_SERVICE } from './TermsOfService';
import { PRIVACY_POLICY } from './PrivacyPolicy';

const LegalPage = ({ type, onBack }) => {
  const content = type === 'terms' ? TERMS_OF_SERVICE : PRIVACY_POLICY;

  return (
    <div className="relative animate-in fade-in slide-in-from-bottom-2 duration-300">
      {/* Sticky Back Button for Mobile Convenience */}
      <button 
        onClick={onBack}
        className="mb-6 flex items-center gap-2 text-teal-600 font-bold hover:text-teal-800 transition-colors"
      >
        <span className="text-xl">←</span> Back to SoulSync
      </button>

      <div className="bg-white p-6 md:p-10 rounded-3xl shadow-sm border border-slate-100 max-h-[80vh] overflow-y-auto">
        <h1 className="text-2xl md:text-3xl font-black text-teal-900 mb-6">
          {type === 'terms' ? 'Terms of Service' : 'Privacy Policy'}
        </h1>
        
        <div className="prose prose-teal max-w-none text-slate-600 leading-relaxed whitespace-pre-wrap text-sm md:text-base">
          {content}
        </div>

        <div className="mt-10 pt-6 border-t border-slate-100">
          <button 
            onClick={onBack}
            className="w-full bg-teal-600 text-white py-4 rounded-2xl font-bold hover:bg-teal-700 transition shadow-lg shadow-teal-100"
          >
            I've read and understood
          </button>
        </div>
      </div>
    </div>
  );
};

export default LegalPage;