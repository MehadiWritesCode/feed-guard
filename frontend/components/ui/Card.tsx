interface CardProps {
  children: React.ReactNode;
  className?: string;
}

export default function Card({ children, className = "" }: CardProps) {
  return (
    <div
      className={`bg-gray-900 border border-gray-800 rounded-lg p-6 hover:border-gray-700 transition ${className}`}
    >
      {children}
    </div>
  );
}
