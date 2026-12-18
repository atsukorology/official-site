export interface MapLocation {
    label: string;
    href: string;
}

const locationLinkPattern = /https?:\/\/[^\s<>"'）)]+/gi;

const isGoogleMapsLink = (link: string) => {
    try {
        const { protocol, hostname, pathname, username, password } = new URL(link);
        return protocol === 'https:' && !username && !password && (
            (hostname === 'maps.app.goo.gl' && pathname !== '/') ||
            (hostname === 'goo.gl' && pathname.startsWith('/maps/')) ||
            (hostname === 'maps.google.com' || hostname === 'maps.google.co.jp') ||
            (['google.com', 'www.google.com', 'google.co.jp', 'www.google.co.jp'].includes(hostname) &&
                (pathname === '/maps' || pathname.startsWith('/maps/')))
        );
    } catch {
        return false;
    }
};

export const getMapLocation = (location: string | null): MapLocation | null => {
    if (!location) return null;

    const links = location.match(locationLinkPattern) ?? [];
    const label = location.replace(locationLinkPattern, '').trim();
    const directLink = links.find(isGoogleMapsLink);

    if (directLink) return { label: label || '地図を開く', href: directLink };
    if (!label) return null;

    return {
        label,
        href: `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(label)}`,
    };
};
