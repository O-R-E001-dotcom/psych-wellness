
import { useDispatch, useSelector } from 'react-redux';
import { clearEmergency } from '../features/chat/chatSlice';

const SafetyModal = () => {
  const dispatch = useDispatch();
  const { isEmergency, emergencyResources } = useSelector((state) => state.chat);

  if (!isEmergency) return null;

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm">
      <div className="bg-white rounded-3xl max-w-lg w-full p-8 shadow-2xl border-t-8 border-red-500 animate-in fade-in zoom-in duration-300">
        <div className="text-center mb-6">
          <div className="bg-red-100 w-16 h-16 rounded-full flex items-center justify-center mx-auto mb-4">
            <span className="text-3xl">🆘</span>
          </div>
          <h2 className="text-2xl font-bold text-gray-900">We care about your safety</h2>
          <p className="text-gray-600 mt-2">
            I'm an AI, and I can't provide the help you need right now. Please reach out to one of these professional services immediately.
          </p>
        </div>

        <div className="space-y-3">
          {emergencyResources.map((resource, index) => (
            <div key={index} className="flex items-center justify-between p-4 bg-red-50 rounded-2xl border border-red-100">
              <div>
                <p className="font-bold text-red-900">{resource.name}</p>
                <p className="text-red-700 text-sm">{resource.number}</p>
              </div>
              <a 
                href={`tel:${resource.number}`}
                className="bg-red-600 text-white px-5 py-2 rounded-full font-bold hover:bg-red-700 transition shadow-sm"
              >
                Call Now
              </a>
            </div>
          ))}
        </div>

        <button 
          onClick={() => dispatch(clearEmergency())}
          className="mt-8 w-full py-3 text-gray-400 hover:text-gray-600 transition text-sm font-medium underline"
        >
          Close this window (I am safe now)
        </button>
      </div>
    </div>
  );
};

export default SafetyModal;