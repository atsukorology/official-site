import React from 'react';
import { motion } from 'framer-motion';

interface InfoPanelProps {
    icon: React.ReactNode;
    title: string;
    content: React.ReactNode;
    borderColor?: string;
    backgroundColor?: string;
    variant?: 'dark' | 'light';
}

const InfoPanel: React.FC<InfoPanelProps> = ({
    icon,
    title,
    content,
    backgroundColor = 'transparent',
    variant = 'dark',
}) => {
    const isDark = variant === 'dark';

    return (
        <motion.div
            className="mb-8"
            initial={{ opacity: 0, x: -20 }}
            whileInView={{ opacity: 1, x: 0 }}
            viewport={{ once: true }}
            transition={{ duration: 0.5 }}
        >
            {/* タイトル（スマホではアイコンを見出しの横に置き、本文を全幅にする） */}
            <div className="flex items-center gap-3 md:block">
                <h2 className={`text-lg md:text-2xl lg:text-3xl font-semibold mb-3 pt-2 tracking-wider border-b pb-2 inline-block ${isDark ? "text-blue-200 border-slate-700" : "text-blue-600 border-slate-300"}`}>{title}</h2>
                {/* スマホでは3つのイラストが同じ大きさに見えるよう、共通の枠に収める */}
                <div className="md:hidden flex-shrink-0 opacity-80 flex h-11 w-14 items-center justify-center [&>div]:!w-14 [&_svg]:block [&_svg]:h-11 [&_svg]:w-14">
                    {icon}
                </div>
            </div>
            <div className={`flex items-start justify-between pb-4 rounded-md bg-${backgroundColor}`}>
                {/* テキストコンテンツ */}
                <div className="flex-grow min-w-0 w-full pt-2">
                    {/* コンテンツ（スマホでは右端まで文字が入るよう両端揃えにし、行の均しを止める） */}
                    <div className={`font-light leading-relaxed w-full text-justify [text-justify:inter-character] [&_p]:[text-wrap:wrap] md:text-left md:[text-justify:auto] md:[&_p]:[text-wrap:pretty] ${isDark ? "text-slate-300" : "text-slate-600"}`}>
                        {content}
                    </div>
                </div>

                {/* アイコン（PCのみ本文の右側） */}
                <div className="hidden md:block ml-8 flex-shrink-0 opacity-80">
                    {icon}
                </div>
            </div>
        </motion.div>
    );
};

export default InfoPanel;