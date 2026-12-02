
import { useSelector } from 'react-redux';

const themes = {
  joy: { img: 'https://images.unsplash.com/photo-1470252649358-96949c73e794?auto=format&fit=crop&q=80&w=800', msg: 'The world blooms with you.' },
  sadness: { img: 'https://images.unsplash.com/photo-1494500764479-0c8f2919a3d8?auto=format&fit=crop&q=80&w=800', msg: 'Rest in the quiet calm of the water.' },
  fear: { img: 'https://images.unsplash.com/photo-1441974231531-c6227db76b6e?auto=format&fit=crop&q=80&w=800', msg: 'The forest is deep and steady. Breathe.' },
  neutral: { img: 'https://images.unsplash.com/photo-1506744038136-46273834b3fb?auto=format&fit=crop&q=80&w=800', msg: 'A moment of peace for your soul.' }
};

const TherapeuticVisual = () => {
  const emotion = useSelector(state => state.chat.currentEmotion);
  const theme = themes[emotion] || themes.neutral;

  return (
    <div className="relative rounded-3xl overflow-hidden shadow-lg h-64 mb-6 transition-all duration-1000">
      <img src={theme.img} alt="Therapeutic Visual" className="w-full h-full object-cover" />
      <div className="absolute bottom-0 left-0 right-0 p-4 bg-gradient-to-t from-black/60 to-transparent">
        <p className="text-white italic text-sm text-center">{theme.msg}</p>
      </div>
    </div>
  );
};

export default TherapeuticVisual;