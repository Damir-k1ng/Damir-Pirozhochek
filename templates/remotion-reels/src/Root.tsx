import {Composition} from 'remotion';
import {Reels, reelsSchemaDefaults, ReelsProps, totalFrames} from './Reels';

export const RemotionRoot: React.FC = () => (
  <Composition
    id="Reels"
    component={Reels}
    width={1080}
    height={1920}
    fps={30}
    durationInFrames={totalFrames(reelsSchemaDefaults)}
    defaultProps={reelsSchemaDefaults}
    calculateMetadata={({props}: {props: ReelsProps}) => ({
      durationInFrames: totalFrames(props),
    })}
  />
);
