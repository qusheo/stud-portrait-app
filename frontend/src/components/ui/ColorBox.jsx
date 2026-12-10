import './ColorBox.scss';

export const BOX_COLOR = {
    GRAY: 'hsla(210, 20%, 98%, 0.75)',
    RED: 'var(--result-low-bgr)',
    YELLOW: 'var(--result-medium-bgr)',
    GREEN: 'var(--result-high-bgr)',
    BLUE: 'rgba(190, 229, 235, 0.75)'
};

/**
 * @description Цветной индикатор.
 * @param {string} props.color Цвет фона индикатора.
 * @param {string} props.type Тип индикатора.
 */
function ColorBox({ color = undefined, type = undefined }) {
    const color_ = type ? BOX_COLOR?.[type] : color;
    return (
        <span
            className="ColorBox"
            style={{
                '--background': color_ ?? BOX_COLOR.GRAY
            }}
        />
    );
}

export default ColorBox;
