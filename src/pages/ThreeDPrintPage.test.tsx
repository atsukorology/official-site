import React from 'react';
import { render, screen, within } from '@testing-library/react';
import '@testing-library/jest-dom';
import ThreeDPrintPage from './ThreeDPrintPage';
jest.mock('react-router-dom', () => ({ Link: 'a' }), { virtual: true });

test('shows the zodiac lamp and offers one shared order link and leaves the lamp card unpriced', () => {
    Object.defineProperty(window, 'IntersectionObserver', {
        configurable: true,
        value: class { observe() {} unobserve() {} disconnect() {} },
    });
    render(<ThreeDPrintPage />);
    const product = screen.getByRole('heading', { name: '12星座ランプ' }).closest('article');
    expect(product).not.toBeNull();
    const card = within(product!);
    expect(card.getByText('山並みに浮かぶ12星座の灯り')).toBeInTheDocument();
    expect(card.queryByText(/4,000/)).not.toBeInTheDocument();
    expect(card.getByRole('img', { name: '山並みと星座が灯る12星座ランプ' })).toHaveAttribute('src', 'zodiac-lamp.webp');
    const url = 'https://www.instagram.com/the_sheep_company/';
    expect(card.queryByRole('link')).not.toBeInTheDocument();
    const link = screen.getByRole('link', { name: 'Instagramで注文・お問い合わせ @the_sheep_company' });
    expect(link).toHaveAttribute('href', url);
    expect(link).toHaveAttribute('target', '_blank');
    expect(screen.getAllByRole('link').filter((item) => item.getAttribute('href') === url)).toHaveLength(1);
});
