import {cleanup,fireEvent,render,screen} from '@testing-library/react';
import {afterEach,expect,it,vi} from 'vitest';
import {RemnantSvg} from '../features/cutting/RemnantSvg';
afterEach(cleanup);
const remnant={remnant_id:'R-test',length_mm:1000,width_mm:800};
const part={part_id:'P-test',x_mm:5,y_mm:5,w_mm:450,h_mm:370,rot:0 as const,state:'locked_placement' as const};
it('selects the real SVG part with Enter and Space without changing its geometry',()=>{
 const select=vi.fn();render(<RemnantSvg remnant={remnant} parts={[part]} onPartSelect={select} />);
 const button=screen.getByRole('button',{name:/P-test.*закреплена/});fireEvent.keyDown(button,{key:'Enter'});fireEvent.keyDown(button,{key:' '});expect(select).toHaveBeenCalledTimes(2);expect(select).toHaveBeenLastCalledWith(part);
 const rect=button.querySelector('rect')!;expect(rect).toHaveAttribute('x','5');expect(rect).toHaveAttribute('width','450');
});
it('never draws cuts or a fictional defect zone on a tempered whole piece',()=>{
 const {container}=render(<RemnantSvg remnant={{...remnant,tempered:true,defect:true}} parts={[part]} />);
 expect(screen.getByText(/Калёное: деталь целиком/)).toBeVisible();expect(container.querySelectorAll('.svg-part,.svg-edge,.svg-gap')).toHaveLength(0);
});
